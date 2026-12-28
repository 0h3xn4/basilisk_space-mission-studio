## Pictures in the guides (PIC-1 to PIC-3, 2026-12-28)

The owner asked for a better repository for newcomers (2026-12-27), to do
once more when the detailed satellites are in.

- **PIC-1 (a picture where a guide first shows a page):** a guide that
  starts with a page of the app shows that page. One picture per guide is
  enough. `scripts/capture_screenshots.py` makes each of them, so a new
  release can make them again.
- **PIC-2 (the 3D View is the first picture of the two READMEs):** it
  tells a newcomer faster than a form what the app is for. The arrows and
  the fields of view are off in it, which is a setting of the view. The
  satellite, the orbit and the light are the run's.
- **PIC-3 (the depth planes follow the camera):** Plotly's near plane
  is at 0.01 and its far plane at 1000, in units of the model's size. A
  blanket 3 mm over a panel then has the same depth as the panel. The page
  sets the near plane to a tenth of the distance from the camera to the
  centre of the view. The far plane is at four times that distance, or at
  20 if that is more. Plotly has no option for
  this, so the page sets its two properties. If a later Plotly has them no
  more, the view works as before.
