# Design Note: SHELLgrammite                                        
                                       █    ░                                       
                                      ▒                                             
                                      ░      ▓                                      
                                             ▓                                      
                                      ▓      ▒                                      
                                 ▒    ▒      ▓    ▓                                 
                                   ▓   ▓    ▒   █                                   
                                      ▒▓██▒▒▓▓                                      
                                   ░   █▓███▓                                       
            ░█▒▒░░░▒░░▒░░▒          █  ▓▒░▓██░ ▓          ▒░▒░█▒▒░▒░▒█░             
        ░░░░░▒░▒░░▒░░░░▒▒▓ ▒▒░▒░░       ████  ░   ▒░▒▒▒▒░▒▒▒░░▓░ ░░░░░░░░░▒▒        
      ▒▒ ░▒░░░▓░░░ ░▒ ░░░ ▒▒░░█░▒█░░  ░ ▒░▒▒ █ ▓▒░░░▒█░ ░▓░  ▒░ ░░░░░░░▒░░░░░▒      
       ░░░▒▒▓░░░▒░░▒░░░░ ░░░█░░░░░░░░▓▓░░██ █▒▓░░░░░░░░░░░░░░░░▓░░░░░▒░░▒▒▒▒░       
           ░░░░░░░░░░░ ▒░░░░░░░▒░░░░▒ ▓▒████░▒  ▒      ▓░░░░░░░░░░░░░░░░░           
              ▒█░▓░░░░░░░░░░░░▓░▒░░▒▒▒▓█▓█▓█▒░▒▒░▓▒░░▒▒░░░░▒░░░░░░▒▒░▓              
           ░░░▒░░░░▒  ░░ ░▒░░░▒░░▒░░▓░▒░████░░ ░░░▒░░░ ░░▒░▒░  ░░░▒░░░░░█           
          ░░░░▒▓░░░▒░░░░░▓░░░░░░░░ ░░▒░ ▓▒▓█ ░░  ░▒░░░ ░░░▓░░░░░░░▓░░░░░░░          
            ░░░░░▒▒░░░░░▒░░░░░░░░░ ░░░░ ████ ▒▒░░░░  ░░░░░░░▒░░░░░░░░░░░░           
                     ░░░░░░░░░░░ ░ ░▒░  ▒░██  ░░░░▒░▒░░░░░░░░░░░                    
                                ░░░░    ▓░▓▓    ░░░░░                               
                                        ▒░▓▒                                        
                                        ▓ ▓▒                                        
                                        ▓░▓▓                                        
                                        ▒▒█▓                                        
                                        ▒░█▒                                        
                                         ▒█                                         
                                         ▒█                                         

**Name and identity-** *SHELLgrammite*, a **Bug Detective**. The name combines **shell**, the terminal where developers run their tests, with **hellgrammite**, the larva of the dobsonfly: a real bug native to North America that hunts other aquatic bugs.

**Intended user-** A beginner programmer, such as an intro CS student, who has experience with Python but has little to no experience with testing & reading pytest output. They want to know whether a failing test means the code is wrong, which requirement it breaks, and what to try next.

**Purpose-** SHELLgrammite investigates a small bundled Python program by reading its written requirements and running its supplied tests. It then explains the most important result in plain language with the actual test output as evidence.

## The two tools

| Tool | Input | Output |
|---|---|---|
| `inspect_case(case_id)` | a bundled case ID (`calculator`, `task_counter`, or `average`) | the written requirements, source code, and supplied test code |
| `run_checks(case_id)` | the same case ID | the pytest command, status, exit code, and test output |

## Workflow

1. The user selects a case and enters a request, or keeps the default: *"Investigate this program and explain the most important result to a beginner."*
2. The controller sends the system prompt, case ID, and request to the model (`gemini-3.5-flash-lite`).
3. The model replies with a JSON action and a short explanation.
4. The controller validates the action: the tool must exist, the case ID must be the selected case, and the request must be within the limits.
5. The controller runs the real tool, records the result in the trace, and sends the observation back to the model.
6. Steps 3–5 repeat. The model cannot finish until both `inspect_case` and `run_checks` have run; an early final answer is rejected and the rejection is shown in the trace.
7. The model returns a final report: requirement, finding, explanation, next step, and limitation.
8. The app shows the report next to the verdict, which comes from pytest's exit code:
   - **0** means all supplied checks passed.
   - **1** means a test failed, which is a confirmed mismatch with a requirement.
   - **Any other code or a timeout** means the test tool didn't run properly, which is not evidence of a bug.

**Limits-** At most 4 tool runs and 5 model calls per investigation. If the limit is reached, the app shows the evidence without an AI conclusion. Malformed replies, unsupported case IDs, tool errors, timeouts, and model outages or quota errors all produce a clear message instead of a crash or a hallucinated result.

## What the developer must decide (not the agent)

- **Whether the requirements are correct-** The agent treats `case_requirements.json` as the definition of correct; it can't judge whether a requirement is right.
- **Whether a change is acceptable-** Changing `//` to `/` in `divide` changes what the program returns. That's a **bug fix**, not a refactor. The agent may suggest it but never edits the code.
- **Whether the evidence supports the finding-** The app shows the raw test output and flags contradictions, such as the model saying "all tests passed" when pytest reported a failure. The developer makes the final call.
- **What else should be tested-** Passing the supplied tests doesn't prove the program is correct. For example, the task_counter tests don't cover a missing `done` field, but the requirements say that field is always present, so it's out of scope rather than a bug.

## How the personality affects presentation but not the output

SHELLgrammite speaks like a calm detective ("The evidence shows…", "Case note:") and briefly explains terms such as *assert*, *exit code*, and *floor division*. The personality only changes how results are worded. The pass/fail verdict comes from pytest's exit code in the controller, and every claim must cite the tool output, so the tone can't change what the evidence says. If the user asks for a simpler explanation or a suggested next test, the wording changes while the verdict and test output stay the same.