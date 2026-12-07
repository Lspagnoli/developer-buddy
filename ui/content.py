APP_TITLE = "SHELLgrammite"
TAGLINE = "A Bug Detective for beginner programmers"
DESCRIPTION = (
    "SHELLgrammite investigates a small bundled Python program by reading its written requirements "
    "and running its supplied tests. It then explains the most important result in plain language, "
    "backed by the actual test output."
)
NAME_STORY = (
    "**SHELLgrammite** = *shell* (the terminal where tests run) + *hellgrammite* "
    "(a real bug larva that hunts other bugs)."
)
HOOK = "The hellgrammite is an unmatched underwater hunter. Bugs fear him... and yours will too."
SPINNER = "SHELLgrammite is turning over rocks for evidence…"

CASES = {
    "calculator": "calculator: a Calculator class (add, subtract, multiply, divide)",
    "task_counter": "task_counter: count the completed tasks in a list",
    "average": "average: the mean of a list of numbers (optional extra case)",
}

TASK_HELP = "Try: 'Explain this like I'm brand new to Python' or 'Suggest one next test.'"

GLOSSARY = {
    "Requirement": "A written rule for what the program must do. Here, case_requirements.json defines correct behavior.",
    "Test": "A small program that runs the code with chosen inputs and checks the result. Given these inputs, when I run the function, then this result should happen.",
    "assert": "The line inside a test that checks a result, e.g. assert divide(7, 2) == 3.5. If it is false, the test fails.",
    "pytest": "The tool that runs Python tests and reports which passed and which failed.",
    "Exit code": "A number pytest returns when it finishes. 0 = all tests passed, 1 = some tests failed, anything else = pytest itself could not run the tests.",
    "Floor division (//)": "Division that rounds down to a whole number: 7 // 2 is 3. Normal division (/) keeps the fraction: 7 / 2 is 3.5.",
    "Bug fix vs. refactor": "A bug fix changes what the program returns. A refactor makes code cleaner WITHOUT changing what it returns.",
}