### Changed

- **The installer builds survive a short outage of the data sources**
  (CI-10). The release and Windows installer workflows reuse the
  reference data that CI keeps in its cache, after a checksum check.
  The installers carry the same files as before.
