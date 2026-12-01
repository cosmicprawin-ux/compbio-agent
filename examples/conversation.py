"""Print a reproducible, scripted conversation through the Agent runtime.

Run from an installed Agent checkout with `python examples/conversation.py`.
The walkthrough uses the bundled synthetic RMSD skill and no model service.
"""
from pathlib import Path
import tempfile

from compbio_agent.cli import demo


def main():
    with tempfile.TemporaryDirectory() as folder:
        result = demo(Path(folder))
    print("Scripted offline walkthrough")
    print("Skill read: " + ", ".join(result["skills"]))
    print()
    print("You: What should I check before comparing RMSD traces?")
    print("CompBio: " + result["first_answer"])
    print()
    print("You: Continue with that RMSD task. What should I record?")
    print("CompBio: " + result["followup_answer"])
    print()
    print(f"Session: {result['turns']} saved turns")


if __name__ == "__main__":
    main()
