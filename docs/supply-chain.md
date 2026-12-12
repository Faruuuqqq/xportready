# Supply chain checks

The supply-chain workflow resolves Python 3.12 base dependencies in a fresh Linux virtual environment and npm dependencies from the public registry. It emits only generated public dependency metadata for review and uploads candidate locks. A successful resolver is not a verified lock until the generated files are committed and CI actually installs from them. Optional embedding/OCR dependencies and base image digests need separate locking.

The image scan exports each locally built application image to a tar archive and scans it with Anchore Grype. No Docker socket, credentials or write token are passed to the scanner. The scan uses a versioned scanner image, not a digest pin. Scanner and advisory database availability may affect execution. Reports are informational until individual vulnerabilities are assessed; scan execution success is not a zero-vulnerability guarantee. Do not ignore scanner execution errors.

No production image or cloud account is touched. Do not include customer data, private registry URLs or credentials in lock generation or images.
