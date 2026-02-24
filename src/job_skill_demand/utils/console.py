def _progress(msg: str, pad: int = 30) -> None:
    print("\r" + msg + " " * pad, end="")
