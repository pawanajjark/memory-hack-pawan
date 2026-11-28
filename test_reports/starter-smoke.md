# Starter smoke tests

Date: 28 November 2026. Run twice before implementation using `python3 scripts/smoke_test.py` from the project directory.

Both runs reported **ALL PASSED: 17/17**. Python 3.12.16 and the practice files were present. Mock world health, REST and MCP protocol tools, tenant isolation, proxy restrictions, input caps and request budgets passed. The smoke test ran all 20 practice questions and 8 jobs without request errors; the empty starter scored 0.7/100 with the offline judge.

The official MCP SDK client check was **skipped** because `mcp` was not installed; the protocol checks passed. The proxy test used a mock and did not validate a real runtime key. The starter submission check expected the prompt-history export to be absent.

The second run reported logs under `/var/folders/6y/wz57bfgs2d71zs92r9f1s94w0000gp/T/smoke_7fbygo5y` (temporary files may be removed by the OS).
