### Fixed

- **Meshed thermal analyses no longer slow down several times when the
  computer is busy.** The meshed solver made and applied its
  preconditioner with numpy's BLAS/LAPACK, whose thread pool stalls when
  other programs or a parallel test run keep the processors busy: one
  inverse of template 48's 186-node network took 0.7 s instead of
  2.5 ms, and a case took 57 s instead of 12 s with four solves side by
  side. The solver now stays off that thread pool. Results are the same
  to 2e-11 K.
