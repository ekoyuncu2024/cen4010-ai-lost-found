# Contributing

This repository is a bounded CEN 4010 course prototype. Changes should preserve the documented human-authority boundary and requirement IDs.

1. Create a focused branch.
2. Add or update a test for behavior changes.
3. Run `pytest` before opening a pull request.
4. Do not commit credentials, private lost-property data, or personally identifying information.
5. Changes to matching rules or model behavior must update the configuration version and rerun the regression scenarios.
6. Do not add any path that lets model output directly mark property Returned/Released.
