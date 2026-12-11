# Cross-check of switchback MGPS and MaxSPRT against R reference packages (R-027.4).
# Reads tests/r/inputs.json (synthetic, written by infra/audit/r_crosscheck.py) and writes
# tests/r/r_output.json. Run inside rocker/r-ver (see infra/audit/r_crosscheck.py).
suppressPackageStartupMessages({
  library(jsonlite)
  library(openEBGM)
  library(Sequential)
})
inp <- fromJSON("tests/r/inputs.json")
cells <- data.frame(N = inp$cells$N, E = inp$cells$E)
theta <- unlist(inp$theta)

out <- list(
  versions = list(
    R = R.version.string,
    openEBGM = as.character(packageVersion("openEBGM")),
    Sequential = as.character(packageVersion("Sequential")),
    repos = unname(getOption("repos")[["CRAN"]])
  ),
  negLLzero = negLLzero(theta, cells$N, cells$E),
  negLL_nstar1 = negLL(theta, cells$N[cells$N >= 1], cells$E[cells$N >= 1], N_star = 1)
)

q <- data.frame(N = inp$queries$N, E = inp$queries$E)
qn <- Qn(theta, q$N, q$E)
out$queries <- list(
  N = q$N, E = q$E, Qn = qn,
  EBGM = ebgm(theta, q$N, q$E, qn, digits = 8),
  EB05 = quantBisect(5, theta, q$N, q$E, qn, digits = 7)
)

# exploreHypers fits from every starting point (nlminb); keep the best likelihood among those
# that converged. autoHyper's agreement check is not used: the Python fit also keeps the best
# of several starts, and the comparison is on the likelihood reached.
best_fit <- function(data, zeroes, n_star, nll) {
  ex <- exploreHypers(data, theta_init = inp$theta_init, squashed = FALSE, zeroes = zeroes,
                      N_star = n_star, method = "nlminb", max_pts = nrow(data))
  est <- ex$estimates
  ok <- est[est$converge == 0 & !is.na(est$a1_hat), ]
  values <- apply(ok[, c("a1_hat", "b1_hat", "a2_hat", "b2_hat", "p_hat")], 1, nll)
  best <- as.numeric(ok[which.min(values), c("a1_hat", "b1_hat", "a2_hat", "b2_hat", "p_hat")])
  list(theta = best, negLL = min(values), starts_converged = nrow(ok), starts = nrow(est))
}
out$fit_zeroes <- best_fit(cells, TRUE, NULL, function(t) negLLzero(t, cells$N, cells$E))
pos <- cells[cells$N >= 1, ]
out$fit_nstar1 <- best_fit(pos, FALSE, 1, function(t) negLL(t, pos$N, pos$E, N_star = 1))

out$maxsprt <- lapply(inp$maxsprt_horizons, function(t) {
  list(T = t, cv = CV.Poisson(SampleSize = t, D = 0, M = 1, alpha = 0.05))
})

write_json(out, "tests/r/r_output.json", digits = NA, auto_unbox = TRUE, pretty = TRUE)
