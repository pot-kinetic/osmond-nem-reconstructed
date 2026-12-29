# Weekly simulation of a mostly renewable National Electricity Market (NEM), in R.
#
# Port of the Python reconstruction of David Osmond's published method, in src/ of this repository:
#   https://github.com/pot-kinetic/osmond-nem-reconstructed
# It is not Osmond's code. His hydro and storage dispatch rules are unpublished, so dispatch here is a linear optimisation.
#
# Install once:  install.packages(c("highs", "nanoparquet"))
# Run in r/:     Rscript osmond_nem.R           all cases
#                Rscript osmond_nem.R single    single-region cases only
#                In RStudio, set the working directory to r/ and source the file (all cases).
# Input:         ../data/ (half-hourly NEM data, Osmond's published weekly results), ../results/ (Python, for the comparison)
# Output:        r/results/ (weekly tables, summary, comparisons, chart)
#
# Units: MW for power, MWh for energy inside the model, GWh in the weekly tables. Times are NEM time (UTC+10).
# "Other" is demand not met by wind, solar, hydro or storage. "vre" is wind, solar farm and rooftop solar output.

suppressPackageStartupMessages({
  library(highs)
  library(nanoparquet)
})

# ---- Settings ----------------------------------------------------------------------------------------------------

DATA <- "../data"; PYTHON <- "../results"               # shared with the Python version
REGIONS <- c("nsw", "qld", "vic", "sa", "tas")
TARGET <- c(wind = 0.60, solar = 0.20, rooftop = 0.25)  # share of the previous 365 days' demand
POWER <- 24e3; ENERGY <- 120e3; RTE <- 0.9              # storage: MW, MWh, round-trip efficiency
HYDRO_MIN <- 200; HYDRO_MAX <- 6000                     # MW
DT <- 0.5                                               # hours per step
DAY <- 48; WEEK <- 336; YEAR <- 17520                   # steps
START <- as.POSIXct("2021-08-25", tz = "UTC")           # first simulated week
SHORT_FORESIGHT <- as.POSIXct("2025-06-01", tz = "UTC") # foresight is 24 h before this date and 16 h after it
FIRST4 <- 209                                           # weeks in the four-year period, to 26 August 2025
LAST52 <- 226                                           # the latest 52 weeks are those after this week number

# Objective weights, per MWh unless stated
C_OTHER <- 100     # "other" energy
C_HYDRO <- 10      # hydro (replaced each week by the water value when hydro is limited by water)
C_SPILL <- 0       # curtailment
C_CHARGE <- 0.02   # charging
C_LINK <- 0.01     # transfer between regions
C_PEAK <- 500      # per MW of peak "other" inside the window
V_HIGH <- 15       # value of charge left at the end of the window

# Transfer limits, MW: from, to, forward, reverse
link <- function(from, to, fwd, rev) data.frame(from = match(from, REGIONS), to = match(to, REGIONS), fwd = fwd, rev = rev)
links_with <- function(pec) rbind(   # pec: Project EnergyConnect limit, NSW-SA
  link("nsw", "qld", 1000, 1600),    # QNI and Terranora
  link("vic", "nsw", 1000, 400),
  link("sa", "vic", 850, 870),       # Heywood and Murraylink
  link("nsw", "sa", pec, pec),
  link("tas", "vic", 594, 478))      # Basslink
LINKS <- list(
  unlimited = transform(links_with(0), fwd = 1e5, rev = 1e5),
  none = links_with(0)[0, ],
  pec150 = links_with(150),          # EnergyConnect limit in October 2026
  today = links_with(350),           # highest EnergyConnect flow, November and December 2026
  pec650 = links_with(650),          # EnergyConnect fully commissioned
  planned = rbind(links_with(650),
                  link("vic", "nsw", 1890, 1670),    # VNI West
                  link("tas", "vic", 750, 750)),     # Marinus Stage 1
  # highest 5-minute flow on each link, 1 October to 28 December 2026
  highflow = rbind(link("nsw", "qld", 982, 1538), link("vic", "nsw", 1757, 1531), link("sa", "vic", 836, 818),
                   link("nsw", "sa", 350, 350), link("tas", "vic", 597, 478)))

# Hydro by state (nsw, qld, vic, sa, tas). Energy shares: natural inflow, AEMO 2026 ISP generation outlook, 2026-27.
HYDRO_SHARE <- c(2.46645557, 0.88652139, 3.11063358, 0, 8.53638945)
HYDRO_SHARE <- HYDRO_SHARE / sum(HYDRO_SHARE)
HYDRO_CAP <- c(1991.2, 136.3, 1975.7, 0, 1896.8)
HYDRO_CAP <- HYDRO_CAP * HYDRO_MAX / sum(HYDRO_CAP)
HYDRO_TWH <- 15                      # yearly refill of the hydro stores, five-region runs

# ---- Input data --------------------------------------------------------------------------------------------------

load_data <- function(path = file.path(DATA, "nem30.parquet")) {
  d <- as.data.frame(read_parquet(path))
  time <- d[["__index_level_0__"]]
  attr(time, "tzone") <- "UTC"
  get <- function(s) as.matrix(d[paste0(s, "_", REGIONS)])
  g <- lapply(c(wind = "wind", solar = "solar", rooftop = "rooftop"), get)
  demand <- unname(get("demand")) + unname(get("rooftop"))   # total demand, including that met by rooftop solar
  i0 <- which(time == START)
  stopifnot(length(i0) == 1, !anyNA(demand), all(abs(diff(as.numeric(time)) - 1800) < 1e-3))
  list(time = time, g = lapply(g, unname), demand = demand, i0 = i0, weeks = (length(time) - i0 + 1) %/% WEEK)
}

# Scale factors for the week starting at row i: target share of the previous 365 days' demand over actual output
scale_factors <- function(d, i) {
  past <- (i - YEAR):(i - 1)
  total <- sum(d$demand[past, ])
  sapply(names(TARGET), function(k) TARGET[[k]] * total / sum(d$g[[k]][past, ]))
}

# ---- Optimisation window -----------------------------------------------------------------------------------------

# Builds the linear programme once; solve_window() then changes only its bounds, so each solve starts from the last basis.
# Columns, for each step: hydro, other, spill, charge, discharge, stored energy (n regions each), then the forward and
# reverse flow on each link. After the last step: peak "other", end-of-window charge (n), and the inputs that change from
# solve to solve, held as columns fixed by their bounds: net demand (n for each step), charge now (n), hydro water left (n).
# The highs package changes many column bounds in one call but only one row at a time, so this form is much faster.
# Rows: power balance and charge balance (n each) for each step; peak definition for each step; end charge (n);
# hydro water left this week (n).
make_window <- function(n, steps, power, energy, hmin, hmax, links, rte = RTE) {
  nl <- nrow(links); eta <- sqrt(rte)
  B <- 6 * n + 2 * nl
  net_col <- B * steps + 1 + n + seq_len(n * steps)
  charge_col <- max(net_col) + seq_len(n); water_col <- charge_col + n
  ncol <- max(water_col)
  nrow <- 2 * n * steps + steps + 2 * n
  k <- rep(seq_len(steps), each = n); r <- rep(seq_len(n), steps)
  col <- function(v, k, r) (k - 1) * B + (v - 1) * n + r            # v: 1 hydro ... 6 stored energy
  bal <- (k - 1) * 2 * n + r; chg <- bal + n
  peak_row <- 2 * n * steps + k
  end_row <- 2 * n * steps + steps + seq_len(n); water_row <- end_row + n
  peak_col <- B * steps + 1; end_col <- peak_col + seq_len(n)
  tri <- list()
  add <- function(i, j, x) tri[[length(tri) + 1]] <<- cbind(i, j, x)
  add(bal, col(1, k, r), 1); add(bal, col(2, k, r), 1); add(bal, col(3, k, r), -1)
  add(bal, col(4, k, r), -1); add(bal, col(5, k, r), 1)
  add(chg, col(6, k, r), 1); add(chg, col(4, k, r), -eta * DT); add(chg, col(5, k, r), DT / eta)
  if (any(later <- k > 1)) add(chg[later], col(6, k[later] - 1, r[later]), -1)
  add(bal, net_col, -1); add(n + seq_len(n), charge_col, -1); add(water_row, water_col, -1)
  add(peak_row, col(2, k, r), 1); add(2 * n * steps + seq_len(steps), peak_col, -1)
  add(end_row, end_col, 1); add(end_row, col(6, steps, seq_len(n)), -1)
  add(water_row[r], col(1, k, r), DT)

  cost <- numeric(ncol); upper <- rep(Inf, ncol)
  cost[col(1, k, r)] <- C_HYDRO * DT; cost[col(2, k, r)] <- C_OTHER * DT
  cost[col(3, k, r)] <- C_SPILL * DT; cost[col(4, k, r)] <- C_CHARGE * DT
  cost[peak_col] <- C_PEAK; cost[end_col] <- -V_HIGH
  upper[col(6, k, r)] <- energy[r]; upper[end_col] <- energy

  link_cols <- integer(0); link_cap <- numeric(0)
  if (nl > 0) {
    s0 <- seq_len(steps) - 1
    for (l in seq_len(nl)) for (dir in 1:2) {
      a <- if (dir == 1) links$from[l] else links$to[l]
      b <- if (dir == 1) links$to[l] else links$from[l]
      j <- s0 * B + 6 * n + 2 * (l - 1) + dir
      add(s0 * 2 * n + a, j, -1); add(s0 * 2 * n + b, j, 1)
      cost[j] <- C_LINK * DT; upper[j] <- if (dir == 1) links$fwd[l] else links$rev[l]
    }
    link_cols <- as.vector(outer(seq_len(2 * nl), s0 * B + 6 * n, `+`))
    link_cap <- upper[link_cols]
  }
  tri <- do.call(rbind, tri)
  A <- Matrix::sparseMatrix(i = tri[, 1], j = tri[, 2], x = tri[, 3], dims = c(nrow, ncol))
  lhs <- c(numeric(2 * n * steps), rep(-Inf, steps + 2 * n))
  rhs <- numeric(nrow)
  model <- highs_model(L = cost, lower = numeric(ncol), upper = upper, A = A, lhs = lhs, rhs = rhs)
  solver <- hi_new_solver(model)
  hi_solver_set_option(solver, "output_flag", FALSE)
  hi_solver_set_option(solver, "threads", 1L)
  hi_solver_set_option(solver, "presolve", "off")

  w <- new.env()
  w$solver <- solver; w$n <- n; w$steps <- steps; w$B <- B; w$nl <- nl
  w$power <- power; w$energy <- energy; w$rte <- rte; w$hmin <- hmin; w$hmax <- hmax
  w$hydro_cols <- col(1, k, r) - 1   # the highs package numbers columns from 0
  w$bound_cols <- c(as.vector(sapply(seq_len(steps), function(k) outer(seq_len(n), c(1, 2, 4, 5), function(r, v) col(v, k, r)))),
                    link_cols) - 1
  w$link_cap <- link_cap; w$input_cols <- c(net_col, charge_col) - 1; w$water_cols <- water_col - 1; w$see <- -1
  w
}

# net: demand less wind and solar, one row per visible step and one column per region. charge: stored energy now.
# Steps beyond the visible ones are switched off. Returns the first step's values.
solve_window <- function(w, net, charge, water = NULL) {
  n <- w$n; see <- nrow(net); on <- seq_len(w$steps) <= see
  if (see != w$see) {
    lower <- upper <- matrix(0, 4 * n, w$steps)
    lower[1:n, on] <- w$hmin
    upper[, on] <- c(w$hmax, rep(Inf, n), w$power, w$power)
    hi_solver_set_variable_bounds(w$solver, w$bound_cols, c(lower, numeric(length(w$link_cap))),
                                  c(upper, w$link_cap * rep(on, each = 2 * w$nl)))
    w$see <- see
  }
  demand <- matrix(0, n, w$steps)
  demand[, on] <- t(net)
  fixed <- c(demand, charge)
  hi_solver_set_variable_bounds(w$solver, w$input_cols, fixed, fixed)
  if (!is.null(water))               # MWh of hydro left this week, never below the minimum output
    hi_solver_set_variable_bounds(w$solver, w$water_cols, numeric(n), pmax(water, w$hmin * DT * see * 1.0001))
  hi_solver_run(w$solver)
  if (hi_solver_status(w$solver) != 7L) stop("no optimal solution: ", hi_solver_status_message(w$solver))
  hi_solver_get_solution(w$solver)$col_value[seq_len(w$B)]
}

# One 7-day run. foresight: hours visible on days 1 to 6, falling to zero over day 7.
run_week <- function(w, net, charge, foresight, water = NULL) {
  out <- matrix(0, WEEK, w$B); n <- w$n
  for (t in seq_len(WEEK)) {
    left <- WEEK - t + 1
    hours <- if (left > DAY) foresight else foresight * left / DAY
    see <- max(1, min(round(hours / DT), left, w$steps))
    x <- solve_window(w, net[t:(t + see - 1), , drop = FALSE], charge, water)
    out[t, ] <- x
    if (!is.null(water)) water <- water - x[1:n] * DT
    charge <- pmin(pmax(x[(5 * n + 1):(6 * n)], 0), w$energy)
  }
  list(x = out, charge = charge)
}

# ---- Simulation --------------------------------------------------------------------------------------------------

# Largest errors in a week's dispatch, recomputed from the inputs: power balance, storage balance, limits (MW or MWh)
check_week <- function(x, net, charge0, links, w) {
  n <- w$n; v <- function(i) x[, ((i - 1) * n + 1):(i * n), drop = FALSE]
  imports <- matrix(0, nrow(x), n); over <- 0
  for (l in seq_len(nrow(links))) {
    f <- x[, 6 * n + 2 * l - 1]; b <- x[, 6 * n + 2 * l]
    imports[, links$to[l]] <- imports[, links$to[l]] + f - b
    imports[, links$from[l]] <- imports[, links$from[l]] - f + b
    over <- max(over, f - links$fwd[l], b - links$rev[l])
  }
  before <- rbind(charge0, v(6)[-WEEK, , drop = FALSE])
  up <- function(m, cap) max(sweep(m, 2, cap))
  c(balance = max(abs(v(1) + v(2) - v(3) - v(4) + v(5) + imports - net)),
    storage = max(abs(v(6) - before - v(4) * DT * sqrt(w$rte) + v(5) * DT / sqrt(w$rte))),
    limits = max(over, up(v(1), w$hmax), up(v(4), w$power), up(v(5), w$power), up(v(6), w$energy), -min(x)))
}

# links: name in LINKS, or "single" for one region. siting: "uniform" (Osmond) or "state" (sited by state demand).
# water: limit hydro by water. half_start: start every week half charged, instead of carrying charge over.
run_case <- function(d, name, links = "single", siting = "uniform", water = links != "single", half_start = FALSE,
                     rte = RTE, foresight = c(24, 16), weeks = seq_len(d$weeks)) {
  t0 <- Sys.time()
  single <- links == "single"
  all_weeks <- d$i0:nrow(d$demand)
  ds <- colSums(d$demand[all_weeks, ]) / sum(d$demand[all_weeks, ])  # state shares of demand
  solar_sites <- ds * (REGIONS != "tas"); solar_sites <- solar_sites / sum(solar_sites)
  if (single) {
    n <- 1; lk <- LINKS$none
    w <- make_window(1, max(foresight) / DT, POWER, ENERGY, HYDRO_MIN, HYDRO_MAX, lk, rte)
  } else {
    n <- 5; lk <- LINKS[[links]]
    w <- make_window(5, max(foresight) / DT, POWER * ds, ENERGY * ds, HYDRO_MIN * HYDRO_CAP / HYDRO_MAX, HYDRO_CAP, lk, rte)
  }
  inflow <- HYDRO_SHARE * HYDRO_TWH * 1e6 / 52.14
  store0 <- inflow * 26; store <- store0           # hydro store: starts at half a year's inflow
  charge <- 0.5 * w$energy
  err <- c(balance = 0, storage = 0, limits = 0)
  rows <- lapply(weeks, function(wk) {
    i <- d$i0 + WEEK * (wk - 1); s <- i:(i + WEEK - 1)
    f <- scale_factors(d, i)
    out <- lapply(names(TARGET), function(k) {
      a <- d$g[[k]][s, ] * f[[k]]
      if (siting == "state" && k != "rooftop") {   # same NEM energy, sited in proportion to state demand
        past <- colSums(d$g[[k]][(i - YEAR):(i - 1), ])
        sites <- if (k == "wind") ds else solar_sites
        a <- sweep(a, 2, ifelse(past > 0, sites * sum(past) / pmax(past, 1), 0), `*`)
      }
      a
    })
    vre <- Reduce(`+`, out); dem <- d$demand[s, ]
    net <- if (single) matrix(rowSums(dem - vre)) else dem - vre
    if (half_start) charge <<- 0.5 * w$energy
    if (water) {
      store <<- store + inflow
      # water value rises from 10 to 20 as the store empties; above about 14 hydro no longer refills batteries
      value <- pmin(pmax(20 - 10 * store / pmax(store0, 1), 5), 20)
      hi_solver_set_objective(w$solver, w$hydro_cols, rep(value * DT, w$steps))
    }
    r <- run_week(w, net, charge, if (d$time[i] < SHORT_FORESIGHT) foresight[1] else foresight[2], if (water) store)
    err <<- pmax(err, check_week(r$x, net, charge, lk, w))
    charge <<- r$charge
    if (water) store <<- store - colSums(r$x[, 1:n]) * DT
    v <- function(j) r$x[, ((j - 1) * n + 1):(j * n), drop = FALSE]
    gwh <- function(m) sum(m) * DT / 1e3
    row <- data.frame(week = wk, start = format(d$time[i], "%Y-%m-%d"), dem = gwh(dem), vre = gwh(vre), other = gwh(v(2)),
                      peak = max(rowSums(v(2))), hydro = gwh(v(1)), spill = gwh(v(3)))
    if (single) return(cbind(row, soc_end = r$charge))
    by_state <- function(prefix, x) setNames(as.data.frame(t(x)), paste0(prefix, REGIONS))
    cbind(row, by_state("o_", colSums(v(2)) / 2e3), by_state("d_", colSums(dem) / 2e3),
          by_state("h_", colSums(v(1)) / 2e3), by_state("p_", apply(v(2), 2, max)))
  })
  t <- do.call(rbind, rows)
  list(name = name, weeks = t, check = err, minutes = as.numeric(difftime(Sys.time(), t0, units = "mins")))
}

CASES <- list(
  list(name = "base_weeks"),
  list(name = "base_weeks_half", half_start = TRUE),
  list(name = "base_rte85", rte = 0.85),
  list(name = "base_foresight16", foresight = c(16, 16)))
for (l in c("today", "pec150", "pec650", "planned", "highflow")) for (s in c("uniform", "state"))
  CASES[[length(CASES) + 1]] <- list(name = paste("r", l, s, "water", sep = "_"), links = l, siting = s)
CASES <- c(CASES, list(
  list(name = "r_unlimited_uniform_water", links = "unlimited"),
  list(name = "r_none_uniform_water", links = "none"),
  list(name = "r_today_uniform_free", links = "today", water = FALSE),
  list(name = "r_today_state_free", links = "today", siting = "state", water = FALSE)))

# ---- Summary and comparison --------------------------------------------------------------------------------------

pct <- function(t) 100 * sum(t$other) / sum(t$dem)
summarise <- function(name, t) {
  a <- t[t$week <= FIRST4, ]
  years <- sapply(0:3, function(y) pct(a[a$week > 52 * y & a$week <= 52 * (y + 1), ]))
  o <- 100 * a$other / a$dem
  r <- data.frame(case = name, other = pct(a), ymin = min(years), ymax = max(years), worst = max(o),
                  worst_wk = a$start[which.max(o)], peak = max(a$peak) / 1e3, curt = 100 * sum(a$spill) / sum(a$vre),
                  hyd = sum(a$hydro) / FIRST4 * 52.14 / 1e3, last52 = pct(t[t$week > LAST52, ]))
  for (q in REGIONS) r[[q]] <- if (is.null(t$o_nsw)) NA else 100 * sum(a[[paste0("o_", q)]]) / sum(a[[paste0("d_", q)]])
  r
}

# Difference between R and Python for each case: four-year figures and the spread of weekly "other", % of demand
compare_python <- function(results) {
  do.call(rbind, lapply(results, function(r) {
    f <- file.path(PYTHON, paste0(r$name, ".csv"))
    if (!file.exists(f)) return(NULL)
    p <- read.csv(f); t <- r$weeks
    p <- p[match(t$week, p$week), ]
    e <- 100 * (t$other / t$dem - p$other / p$dem)
    s <- summarise(r$name, t); q <- summarise(r$name, p)
    data.frame(case = r$name, other_R = s$other, other_Python = q$other, hydro_R = s$hyd, hydro_Python = q$hyd,
               curtailment_R = s$curt, curtailment_Python = q$curt, peak_GW_R = s$peak, peak_GW_Python = q$peak,
               input_max_diff_GWh = max(abs(t$dem - p$dem), abs(t$vre - p$vre)),
               weekly_mean_abs_points = mean(abs(e)), weekly_max_abs_points = max(abs(e)), weeks_over_0.1 = sum(abs(e) > 0.1))
  }))
}

# Single-region run against Osmond's published weekly renewable shares
compare_osmond <- function(base) {
  p <- read.csv(file.path(DATA, "osmond_weekly_results.csv"))
  m <- merge(p, transform(base, model_pct = 100 - 100 * other / dem)[c("week", "model_pct", "hydro")], by = "week")
  m$difference <- m$model_pct - m$renewable_pct
  m
}
osmond_stats <- function(m) {
  g <- list("100%" = m$renewable_pct >= 99.95, "95 to 99.9%" = m$renewable_pct < 99.95 & m$renewable_pct >= 95,
            "below 95%" = m$renewable_pct < 95, "all" = TRUE)
  do.call(rbind, lapply(names(g), function(k) {
    e <- m$difference[g[[k]]]
    data.frame(published_share = k, weeks = length(e), mean_abs = mean(abs(e)), mean = mean(e), largest = max(abs(e)))
  }))
}

# ---- Chart -------------------------------------------------------------------------------------------------------

# Reads the files in r/results/ and writes results/osmond-nem-r.png
draw_chart <- function() {
  blue <- "#2a78d6"; ink <- "#1f1f1d"; muted <- "#52514e"; grid <- "#ecebe7"
  b <- read.csv("results/base_weeks.csv"); b$start <- as.Date(b$start)
  m <- read.csv("results/comparison_with_osmond.csv"); m$week_start <- as.Date(m$week_start)
  s <- read.csv("results/summary.csv"); p <- read.csv(file.path(PYTHON, "summary.csv")); p$case <- sub("[.]csv$", "", p$case)
  labels <- c(base_weeks = "Single region",
    r_unlimited_uniform_water = "Five regions, unlimited transfer",
    r_today_uniform_water = "Present limits, Osmond's siting",
    r_pec650_uniform_water = "EnergyConnect complete, Osmond's siting",
    r_planned_uniform_water = "Also VNI West and Marinus Stage 1, Osmond's siting",
    r_none_uniform_water = "No transfer, Osmond's siting",
    r_today_state_water = "Present limits, siting by state demand",
    r_pec650_state_water = "EnergyConnect complete, siting by state demand",
    r_planned_state_water = "Also VNI West and Marinus Stage 1, siting by state demand")
  s <- s[match(names(labels), s$case), ]; p <- p[match(names(labels), p$case), ]
  png("results/osmond-nem-r.png", width = 2240, height = 1900, res = 160)
  on.exit(dev.off())
  par(oma = c(4.6, 0.5, 4.6, 0.5), family = "sans", fg = muted, col.axis = muted, col.lab = muted, las = 1)
  layout(matrix(1:4, 2, byrow = TRUE), widths = c(2.7, 1), heights = c(1, 1.1))
  title2 <- function(x) mtext(x, side = 3, line = 1, adj = 0, font = 2, cex = 0.95, col = ink)
  key <- function() { par(mar = c(3, 0.5, 3, 0)); plot(NA, xlim = c(0, 1), ylim = c(0, 1), axes = FALSE, ann = FALSE) }

  par(mar = c(3, 4.5, 3, 1))
  plot(b$start, 100 * b$other / b$dem, type = "n", ylim = c(0, 20), xlab = "", ylab = "% of demand", bty = "n", yaxs = "i", xpd = NA)
  title2(sprintf("A. Weekly residual demand, single region (%d weeks)", nrow(b)))
  abline(h = seq(5, 20, 5), col = grid)
  lines(b$start, 100 * b$other / b$dem, col = blue, lwd = 2)
  points(m$week_start, 100 - m$renewable_pct, pch = 21, bg = "white", col = ink, cex = 1.0, lwd = 1.4, xpd = NA)
  key()
  segments(0, 0.86, 0.09, 0.86, col = blue, lwd = 2.5)
  text(0.13, 0.86, "R model, every week", adj = 0, col = ink, cex = 1.1)
  points(0.045, 0.72, pch = 21, bg = "white", col = ink, cex = 1.2, lwd = 1.4)
  text(0.13, 0.72, sprintf("Published by Osmond\n(%d weeks could be read)", nrow(m)), adj = 0, col = ink, cex = 1.1)
  e <- m$difference
  text(0, 0.42, sprintf("R less published, renewable\nshare, percentage points:\nmean absolute %.1f, mean %+.1f,\nlargest absolute %.1f",
                        mean(abs(e)), mean(e), max(abs(e))), adj = 0, col = muted, cex = 1.05)

  par(mar = c(4.5, 27, 3, 2))
  y <- rev(seq_along(labels))
  plot(NA, xlim = c(0, 16), ylim = c(0.4, length(y) + 0.6), yaxt = "n", xlab = "% of demand", ylab = "", bty = "n", xaxs = "i")
  mtext("B. Residual demand by case, 25 August 2021 to 26 August 2025 (209 weeks)", side = 3, line = 1, adj = 0, at = -11.32,
        font = 2, cex = 0.95, col = ink)
  abline(v = seq(5, 15, 5), col = grid)
  rect(0, y - 0.27, s$other, y + 0.27, col = blue, border = NA)
  segments(s$ymin, y, s$ymax, y, col = ink, lwd = 1.6)
  segments(c(s$ymin, s$ymax), rep(y, 2) - 0.1, c(s$ymin, s$ymax), rep(y, 2) + 0.1, col = ink, lwd = 1.6)
  points(p$other, y, pch = 23, bg = "white", col = ink, cex = 1.1, lwd = 1.4)
  text(s$ymax + 0.25, y, sprintf("%.1f", s$other), adj = 0, col = ink, cex = 1.1, xpd = NA)
  axis(2, at = y, labels = labels, tick = FALSE, col.axis = ink, cex.axis = 1.1)
  key()
  rect(0, 0.83, 0.09, 0.89, col = blue, border = NA)
  text(0.13, 0.86, "R model, four-year value\n(also the printed number)", adj = 0, col = ink, cex = 1.1)
  points(0.045, 0.70, pch = 23, bg = "white", col = ink, cex = 1.2, lwd = 1.4)
  text(0.13, 0.70, "Python model, same case", adj = 0, col = ink, cex = 1.1)
  segments(0, 0.56, 0.09, 0.56, col = ink, lwd = 1.6)
  segments(c(0, 0.09), 0.54, c(0, 0.09), 0.58, col = ink, lwd = 1.6)
  text(0.13, 0.54, "Lowest and highest of the\nfour single years, R model\n(not a confidence interval)", adj = 0, col = ink, cex = 1.1)
  text(0, 0.24, "Osmond's siting: every state's\noutput scaled by one factor.\nSiting by state demand: same NEM\nwind and solar farm energy, placed\nin proportion to state demand.", adj = 0, col = muted, cex = 1.05)

  mtext("Simulated NEM residual demand: R version of the Osmond reconstruction", outer = TRUE, side = 3, line = 2.6, adj = 0, at = 0.01,
        font = 2, cex = 1.3, col = ink)
  mtext("Residual demand: share of NEM demand not met by wind, solar, hydro or storage. Storage 24 GW / 120 GWh. Dispatch by linear optimisation, 30-minute steps.",
        outer = TRUE, side = 3, line = 0.9, adj = 0, at = 0.01, cex = 0.85, col = muted)
  mtext(paste("Present limits: interconnector transfer limits with EnergyConnect at 350 MW. EnergyConnect complete: 650 MW. Single region: no transfer limits and no annual hydro limit.",
              "Sources: AEMO NEMWEB data via NEM 2050 explorer (CC BY 4.0), averaged to 30 minutes; D. Osmond weekly posts and RenewEconomy, 29 January 2026.",
              "Independent reconstruction, not Osmond's code. Limits inside states, link losses, outages and demand growth are not modelled.", sep = "\n"),
        outer = TRUE, side = 1, line = 3.4, adj = 0, at = 0.01, cex = 0.75, col = muted)
}

# ---- Run ---------------------------------------------------------------------------------------------------------

main <- function(args = commandArgs(trailingOnly = TRUE)) {
  dir.create("results", showWarnings = FALSE)
  cases <- if ("single" %in% args) CASES[1:4] else CASES
  cores <- min(length(cases), max(1, parallel::detectCores(logical = FALSE), na.rm = TRUE), 8)
  cat("Running", length(cases), "cases on", cores, "processor cores\n")
  cl <- parallel::makePSOCKcluster(cores, outfile = "")
  on.exit(parallel::stopCluster(cl))
  parallel::clusterCall(cl, function(wd) {
    setwd(wd); options(osmond.worker = TRUE); sys.source("osmond_nem.R", envir = globalenv())
    assign("NEM", load_data(), envir = globalenv()); NULL
  }, getwd())
  results <- parallel::clusterApplyLB(cl, cases, function(a) {
    r <- do.call(run_case, c(list(d = NEM), a))
    write.csv(r$weeks, file.path("results", paste0(r$name, ".csv")), row.names = FALSE)
    cat(sprintf("%-28s %.1f min\n", r$name, r$minutes)); r
  })
  s <- do.call(rbind, lapply(results, function(r) summarise(r$name, r$weeks)))
  k <- cbind(case = s$case, as.data.frame(do.call(rbind, lapply(results, `[[`, "check"))))
  p <- compare_python(results); m <- compare_osmond(results[[1]]$weeks)
  write.csv(s, "results/summary.csv", row.names = FALSE)
  write.csv(k, "results/checks.csv", row.names = FALSE)
  write.csv(p, "results/comparison_with_python.csv", row.names = FALSE)
  write.csv(m, "results/comparison_with_osmond.csv", row.names = FALSE)
  show <- function(title, x) {
    num <- sapply(x, is.numeric); x[num] <- lapply(x[num], signif, 4)
    cat("\n", title, "\n", sep = ""); print(x, row.names = FALSE)
  }
  options(width = 200)
  show("Summary, 209 weeks from 25 August 2021 (% of demand; peak GW; hydro TWh/yr)", s)
  show("Largest errors in the dispatch (MW, MWh, MW)", k)
  show("R against Python", p)
  show("Single region against Osmond's weekly results (percentage points)", osmond_stats(m))
  if (nrow(s) == length(CASES)) draw_chart()
  invisible(results)
}

if (!isTRUE(getOption("osmond.worker"))) main()
