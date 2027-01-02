/* The modes of the flight software, and when it goes from one to another.
 *
 *     DETUMBLE  stop the turn after the separation, with the torque rods
 *     SAFE      turn the solar cells to the Sun, with the Sun sensors and the gyro
 *     EARTH     point at the Earth, with the star tracker, the gyro and the GNSS receiver
 *
 * DETUMBLE goes on to SAFE by itself. Only a command goes on to EARTH. The
 * software goes back by itself when a mode cannot do its work any more.
 *
 * This file is yours: use it as you like, without conditions and without any
 * warranty. It is for simulation; test and review it for any other use.
 */
#ifndef MODE_MANAGER_H
#define MODE_MANAGER_H

#include <stddef.h>

typedef enum { MODE_DETUMBLE = 0, MODE_SAFE = 1, MODE_EARTH = 2, MODE_COUNT = 3 } Mode;

/* What the changes of mode look at. */
typedef struct {
    double time_s;     /* [s] */
    double rate_rad_s; /* [rad/s] how fast the body turns */
    int rate_valid;
    int attitude_valid; /* the attitude filter has a good estimate */
    int position_valid; /* the GNSS receiver gives a position */
} ModeInputs;

typedef struct {
    Mode mode;
    double slow_since_s;    /* [s] since when the body turns slowly enough to end the detumble */
    int slow;
    double blind_since_s;   /* [s] since when EARTH misses the attitude or the position */
    int blind;
    ModeInputs inputs;      /* of the last step, for the commands */
} ModeManager;

void mode_manager_init(ModeManager *manager);
/* Goes to another mode when it must; once a step. */
void mode_manager_step(ModeManager *manager, const ModeInputs *inputs);
/* The command "set_mode". 1 when it is done; else 0, with the reason in `reply`. */
int mode_manager_command(ModeManager *manager, int mode, char *reply, size_t reply_size);
const char *mode_name(Mode mode);

#endif
