import logging
from pathlib import Path
def setup_logging(log_dir):
    Path(log_dir).mkdir(exist_ok=True)
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s: %(message)s",
        handlers=[
            logging.StreamHandler(),
            logging.FileHandler(Path(log_dir) / "workerpool.log"),
        ],
    )
    return logging.getLogger("workerpool")