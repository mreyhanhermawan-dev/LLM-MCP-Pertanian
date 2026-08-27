import sys, asyncio
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.argv = ["evaluator", "--limit", "3", "--agent"]
from src.evaluation.evaluator import main  # noqa: E402
asyncio.run(main())
