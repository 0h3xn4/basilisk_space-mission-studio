## The libraries inside Basilisk's wheels (LIC-1, 2026-12-26)

- **LIC-1 Each library inside `bsk` and `bsk-opnav` is a component of its
  own.** The licence gate gave these files to Basilisk, because the
  wheel's list of files names them. So MuJoCo and ten more libraries had
  no entry and no text in the installers. `packaging/legal/components.json` now names
  them, with the texts of the versions shipped. The IJG and libpng
  licences are new on the allowlist: both only ask for their notice. A
  test fails when `bsk` changes its version, or has a library file that
  no entry names.
