# Capstone design: <name>   (two pages at most)

## 1. Problem
Who has it, what they do today, how often, what it costs.

## 2. Success measure
One primary number with a baseline, a target and how it is measured. One guard-rail number.

## 3. Main risk
The worst plausible outcome, who is harmed, and the control that does not depend on the model.

## 4. Scope
In the first slice:            Explicitly not in it:

## 5. Flow
Diagram: input, code checks, model, tools, human approval, output, logs.

## 6. Tools and permissions
| Tool | Reads / writes | Identity used | Approval | Failure behaviour |

## 7. Data
What is sent to the model, what is redacted, what is logged, how long it is kept, who sees it.

## 8. Model, runtime and limits
Model, effort, step limit, timeout, budget. Link the ADR.

## 9. Test plan (week 6)
Case sources, pass thresholds, what blocks a release.

## 10. Rollout, fallback and open questions
