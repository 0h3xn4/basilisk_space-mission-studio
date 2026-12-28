## ICON-1: a failed read of the Earth picture is not kept (2026-12-28)

The icon's Earth layer was kept with `functools.lru_cache`, so a failed
read of `earth_day_2k.jpg` was kept too, until the app restarted. On
Windows another process can hold the file for a moment. That happened in
the Windows job of `develop` at `d9cc93e1`. Now only a made layer is kept;
after a failure the next icon reads the picture again. `_texture_array`
reads with `QImageReader` and logs its reason (`errorString()`) with the
path. A log then shows the cause: the file, an image plugin or a lock.
