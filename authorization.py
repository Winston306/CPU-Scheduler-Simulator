"""Ownership and eligibility rules for the simulator's shared workload."""

from dataclasses import dataclass


@dataclass
class Job:
    jid: int
    arrival: int
    length: int
    owner: str
    held: bool = False


class JobActionDenied(Exception):
    """The requested action cannot be applied to the selected jobs."""


def require_user(username):
    if username is None:
        raise JobActionDenied("Sign in to manage jobs.")


def add_job(jobs, username, jid, arrival, length):
    require_user(username)
    jobs[jid] = Job(jid, arrival, length, username)


def owned_jobs(jobs, username, ids):
    """Validate every selected ID before returning any jobs to change."""
    require_user(username)
    if not ids:
        raise JobActionDenied("Select a job first.")

    selected = []
    for jid in ids:
        job = jobs.get(jid)
        if job is None:
            raise JobActionDenied("A selected job no longer exists. Select it again.")
        if job.owner != username:
            raise JobActionDenied(f"Job {jid} belongs to {job.owner}. Select only your own jobs.")
        selected.append(job)
    return selected


def remove_jobs(jobs, username, ids):
    for job in owned_jobs(jobs, username, ids):
        del jobs[job.jid]


def set_held(jobs, username, ids, held):
    selected = owned_jobs(jobs, username, ids)
    if len(selected) != 1:
        raise JobActionDenied("Select exactly one job to hold or release.")
    job = selected[0]
    if job.held == held:
        state = "held" if held else "eligible"
        raise JobActionDenied(f"Job {job.jid} is already {state}.")
    job.held = held


def eligible_jobs(jobs):
    return [(job.jid, job.arrival, job.length) for job in jobs.values() if not job.held]
