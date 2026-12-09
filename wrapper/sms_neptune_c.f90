! PROTOTYPE ONLY (SpaceMissionStudio Phase 1, NEPTUNE investigation).
! A thin C-binding wrapper around the unmodified NEPTUNE library.
! Units at this interface: km, km/s, km^2 (NEPTUNE's own), epochs as UTC MJD.
module sms_neptune_c

  use iso_c_binding
  use libneptune,             only: init_neptune, propagate
  use neptuneClass,           only: Neptune_class
  use slam_orbit_types,       only: state_t, covariance_t
  use slam_time,              only: time_t, date2string, mjd2gd
  use slam_rframes,           only: getFrameId
  use slam_units,             only: UNIT_KM, UNIT_KMPS
  use slam_types,             only: dp
  use slam_error_handling,    only: hasFailed, getLatestError, resetError, initErrorHandler, setLogfileName
  use neptune_error_handling, only: getNeptuneErrorMessage

  implicit none

  type(Neptune_class), save :: nep
  type(state_t),       save :: cur_state
  type(covariance_t),  save :: cur_cov
  type(time_t),        save :: start_epoch
  logical,             save :: created = .false.
  integer,             save :: n_over = 0
  integer,             save :: over_nm(2, 4000)
  integer,             save :: over_kind(4000)
  real(dp),            save :: over_val(4000)

contains

  subroutine apply_overrides()
    integer :: i, ierr
    do i = 1, n_over
      if (over_kind(i) == 0) then
        ierr = nep%setNeptuneVar("HARMONIC_C", over_nm(1, i), over_nm(2, i), over_val(i))
      else
        ierr = nep%setNeptuneVar("HARMONIC_S", over_nm(1, i), over_nm(2, i), over_val(i))
      end if
    end do
  end subroutine apply_overrides

  ! Override one normalised coefficient (kind 0 = C, 1 = S); applied after each initialisation.
  integer(c_int) function smsn_set_coeff(kind, n, m, val) bind(C, name="smsn_set_coeff")
    integer(c_int), value, intent(in) :: kind, n, m
    real(c_double), value, intent(in) :: val
    n_over = n_over + 1
    over_kind(n_over) = kind
    over_nm(1, n_over) = n
    over_nm(2, n_over) = m
    over_val(n_over) = val
    smsn_set_coeff = 0
  end function smsn_set_coeff

  function c2f(cstr) result(fstr)
    character(kind=c_char), dimension(*), intent(in) :: cstr
    character(len=:), allocatable :: fstr
    integer :: n
    n = 0
    do while (cstr(n + 1) /= c_null_char)
      n = n + 1
    end do
    allocate(character(len=n) :: fstr)
    fstr = transfer(cstr(1:n), fstr)
  end function c2f

  subroutine mjd_to_time(mjd, t)
    real(dp), intent(in) :: mjd
    type(time_t), intent(out) :: t
    t%mjd = mjd
    t%jd = mjd + 2400000.5d0
    call mjd2gd(t)
  end subroutine mjd_to_time

  integer(c_int) function smsn_create(logfile) bind(C, name="smsn_create")
    character(kind=c_char), dimension(*), intent(in) :: logfile
    integer :: ierr
    ierr = setLogfileName(c2f(logfile))
    call initErrorHandler(control='YES', errAction='RETURN', traceback='NO')
    nep = Neptune_class()
    created = .true.
    smsn_create = 0
  end function smsn_create

  integer(c_int) function smsn_set(key, val) bind(C, name="smsn_set")
    character(kind=c_char), dimension(*), intent(in) :: key, val
    smsn_set = nep%setNeptuneVar(c2f(key), c2f(val))
    if (hasFailed()) smsn_set = getLatestError()
  end function smsn_set

  ! Initial state (GCRF, km, km/s) and covariance (GCRF, km^2..., row-major 36).
  integer(c_int) function smsn_set_initial(mjd0, mjd1, r, v, cov) bind(C, name="smsn_set_initial")
    real(c_double), value, intent(in) :: mjd0, mjd1
    real(c_double), intent(in) :: r(3), v(3), cov(36)
    type(time_t) :: t1
    integer :: ierr
    call mjd_to_time(mjd0, start_epoch)
    call mjd_to_time(mjd1, t1)
    ierr = nep%setNeptuneVar("EPOCH_START_GD", date2string(start_epoch))
    ierr = nep%setNeptuneVar("EPOCH_END_GD", date2string(t1))
    cur_state%epoch = start_epoch
    cur_state%r = r
    cur_state%v = v
    cur_state%frame = getFrameId('GCRF')
    cur_state%radius_unit = UNIT_KM
    cur_state%velocity_unit = UNIT_KMPS
    cur_cov%epoch = start_epoch
    cur_cov%frame = getFrameId('GCRF')
    cur_cov%elem = transpose(reshape(cov, (/6, 6/)))
    ierr = nep%setNeptuneVar("INITIAL_STATE", cur_state)
    ierr = nep%setNeptuneVar("INITIAL_COVARIANCE", cur_cov)
    smsn_set_initial = 0
    if (hasFailed()) smsn_set_initial = getLatestError()
  end function smsn_set_initial

  integer(c_int) function smsn_init() bind(C, name="smsn_init")
    integer :: ierr
    ierr = init_neptune(nep, cur_state)
    if (.not. hasFailed()) call apply_overrides()
    smsn_init = 0
    if (hasFailed()) smsn_init = getLatestError()
  end function smsn_init

  ! Propagate from the current state to mjd_to (UTC MJD). reset=1 restarts the integrator.
  ! Mode "keep": the next call starts from the state returned here (consecutive calls).
  integer(c_int) function smsn_step(mjd_from, mjd_to, reset, r, v, cov) bind(C, name="smsn_step")
    real(c_double), value, intent(in) :: mjd_from, mjd_to
    integer(c_int), value, intent(in) :: reset
    real(c_double), intent(out) :: r(3), v(3), cov(36)
    type(time_t) :: epochs(2)
    type(state_t) :: s_out
    type(covariance_t) :: c_out
    integer :: ierr
    call mjd_to_time(mjd_from, epochs(1))
    call mjd_to_time(mjd_to, epochs(2))
    cur_state%epoch = epochs(1)
    cur_cov%epoch = epochs(1)
    if (.not. nep%neptuneInitialized) then
      ierr = init_neptune(nep, cur_state)
      if (.not. hasFailed()) call apply_overrides()
      if (hasFailed()) then
        smsn_step = getLatestError()
        return
      end if
    end if
    call propagate(nep, cur_state, cur_cov, epochs, s_out, c_out, reset /= 0)
    smsn_step = 0
    if (hasFailed()) then
      smsn_step = getLatestError()
      return
    end if
    r = s_out%r
    v = s_out%v
    cov = reshape(transpose(c_out%elem(1:6, 1:6)), (/36/))
    ! Carry the state for the next call (consecutive calls).
    cur_state%r = s_out%r
    cur_state%v = s_out%v
    cur_cov%elem = c_out%elem
  end function smsn_step

  ! Stored ephemeris (OPT_STORE_DATA): number of points.
  integer(c_int) function smsn_n_stored() bind(C, name="smsn_n_stored")
    smsn_n_stored = nep%getNumberOfEphemerides()
  end function smsn_n_stored

  integer(c_int) function smsn_get_stored(idx, mjd, r, v, cov) bind(C, name="smsn_get_stored")
    integer(c_int), value, intent(in) :: idx
    real(c_double), intent(out) :: mjd, r(3), v(3), cov(36)
    type(state_t) :: s
    type(covariance_t) :: c
    s = nep%getNeptuneData(idx)
    mjd = s%epoch%mjd
    r = s%r
    v = s%v
    c = nep%getNeptuneCovarianceData(idx)
    cov = reshape(transpose(c%elem(1:6, 1:6)), (/36/))
    smsn_get_stored = 0
    if (hasFailed()) smsn_get_stored = getLatestError()
  end function smsn_get_stored

  integer(c_int) function smsn_error(buf, n) bind(C, name="smsn_error")
    character(kind=c_char), dimension(*), intent(out) :: buf
    integer(c_int), value, intent(in) :: n
    character(len=255) :: msg
    integer :: i, code, m
    code = getLatestError()
    msg = ""
    if (code /= 0) call getNeptuneErrorMessage(code, msg)
    m = min(len_trim(msg), n - 1)
    do i = 1, m
      buf(i) = msg(i:i)
    end do
    buf(m + 1) = c_null_char
    call resetError()
    smsn_error = code
  end function smsn_error

  integer(c_int) function smsn_dump(fname) bind(C, name="smsn_dump")
    character(kind=c_char), dimension(*), intent(in) :: fname
    call nep%dump_input(c2f(fname))
    smsn_dump = 0
  end function smsn_dump

end module sms_neptune_c
