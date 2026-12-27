## Pipe handles that no process has (2026-12-27)

`test_a_wrong_pipe_address_is_refused_with_the_reason` gave the program the
pipe handles 900 and 901 as ones that were never inherited. On Windows a
program can have a handle 900 of its own. The program then failed later, with
another reason, and so did the test in one CI run. The test now uses 900000 and 900001.
The program is unchanged.
