# CPU Scheduler Simulator

A Tkinter desktop app that simulates and compares CPU scheduling policies
(FIFO, SJF, STCF, and Round Robin), with user login and per-user job ownership.

## Features

- Step through or play back a schedule for each policy, with a short description of how it behaves
- Side-by-side comparison of policies across metrics (bar chart)
- Authentication: salted PBKDF2-HMAC-SHA256 password hashing (`authentication.py`)
- Authorization: users can only remove, hold, or release their own jobs (`authorization.py`)

## Requirements

- Python 3.8+
- Tkinter (bundled with most Python installs; on Debian/Ubuntu: `sudo apt install python3-tk`)

No third-party packages are needed.

## Run

```bash
python scheduler_simulation.py
```

Demo accounts are included in `users.json`:

| Username | Password    |
|----------|-------------|
| user1    | password123 |
| user2    | password123 |

The app has no sign-up screen. To add an account, call
`Authentication().register(username, password)` from a Python shell; it writes to `users.json`.

## Tests

```bash
python -m unittest test_authorization
```

`test_authentication.py` is a manual demo script, not a unittest. Run it with
`python test_authentication.py` and read the printed output.

## Project layout

| File                      | Purpose                                        |
|---------------------------|------------------------------------------------|
| `scheduler_simulation.py` | Tkinter GUI and scheduling algorithms          |
| `authentication.py`       | Registration, login, logout, password hashing  |
| `authorization.py`        | Job ownership and eligibility rules            |
| `test_authorization.py`   | Unit tests for the authorization rules         |
| `test_authentication.py`  | Manual demo script for authentication          |
| `users.json`              | Stored usernames, salts, and password hashes   |


## Acknowledgments

- Scheduling policies and the response/turnaround/wait metrics follow the
  descriptions in *Operating Systems: Three Easy Pieces* (Remzi and Andrea
  Arpaci-Dusseau) and its `cpu-sched` homework simulator
  (https://github.com/remzi-arpacidusseau/ostep-homework). The implementation,
  GUI, authentication, and authorization are our own work.
