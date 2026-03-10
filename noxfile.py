"""Nox sessions for job-skill-demand project."""

import nox


@nox.session(python=["3.12"])
def tests(session):
    """Run the test suite."""
    session.install("-e", ".[dev]")
    session.run("pytest", "-v")


@nox.session(python=["3.12"])
def coverage(session):
    """Run tests with coverage."""
    session.install("-e", ".[dev]")
    session.run(
        "pytest",
        "--cov=job_skill_demand",
        "--cov-report=html",
        "--cov-report=term-missing",
        "-v",
    )


@nox.session(python=["3.12"])
def black(session):
    """Run black code formatter."""
    session.install("black")
    session.run("black", "src/", "tests/", "noxfile.py")


@nox.session(python=["3.12"])
def lint(session):
    """Run linting checks."""
    session.install("flake8")
    session.run("flake8", "src/", "tests/", "noxfile.py")


@nox.session(python=["3.12"])
def type_check(session):
    """Run type checking with mypy."""
    session.install("mypy", "pandas-stubs", "types-requests", "sqlalchemy-stubs")
    session.run("mypy", "src/job_skill_demand")
