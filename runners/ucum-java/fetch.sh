#!/bin/sh
# Fetch the pinned ucum-java jar (no runtime deps) and verify it; then:
#   java -Ducum.version=1.0.12 -cp ucum-1.0.12.jar Run.java cases.jsonl out.jsonl
set -eu
curl -sfLO https://repo1.maven.org/maven2/org/fhir/ucum/1.0.12/ucum-1.0.12.jar
echo "c8d112ceb56082505e7db2cd55cdb1ec5dc75d40bfd78b6e5d33a12162811aaf  ucum-1.0.12.jar" | sha256sum -c -
