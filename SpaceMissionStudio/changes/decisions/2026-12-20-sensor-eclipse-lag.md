## What is left of the sensor eclipse lag (AR-8, 2026-12-20)

SIM6-1 left one lag in place. The coarse sun sensors and the thermal
sensor run after the spacecraft. They read the eclipse factor that the
eclipse model wrote earlier in the same tick. The mid-step work (MSE-1,
LRI-2) changed what that factor is.

- **AR-8 The lag is half a step with rkf78 and dp87, a whole step
  otherwise. It is not changed.** Found by code reading.

  At tick t the
  eclipse model runs before the spacecraft and reads the state of
  t − h. With a mid-step integrator, `engine/mid_step.py` moves that
  state to t − h/2, where the factor is stamped (MSE-2). The sensors
  then read their attitude and Sun direction at t, with the factor of
  t − h/2.

  Away from a shadow edge the factor is the same. Only the
  edge step differs, by about 5 s at the templates' 10 s step.
  **Why not changed:** the fix is a second eclipse evaluation at the
  end-of-step state. It would move every sensor series and control
  result at shadow edges, in every template with these sensors. The lag
  it removes is shorter than a low-orbit penumbra (about 8 to 10 s).
