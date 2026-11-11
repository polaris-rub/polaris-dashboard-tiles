![coverage](https://git.rwth-aachen.de/rwthanalytics/dynexite-dashboard/engine-utils/badges/master/coverage.svg)

# Dynexite Utils Package

The Dynexite Utils Package provides a collection of utility definitions tailored for the analysis of Dynexite xAPI
statements. This package standardizes key xAPI identifiers—including verbs, objects, and extensions—to facilitate
consistent parsing and evaluation of e-assessment data.

# Installation

This package is build to be included using static vendoring within analytics engines. For installation, clone this
repository into a new folder "vendor" within your analytic engine's root. Run './vendor/vendor_utils.sh' - this will
update and commit all changes made within the vendor folder and create a vendoring info file.

# Run tests 

```
python -m unittest

```