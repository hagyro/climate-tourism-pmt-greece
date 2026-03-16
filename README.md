# Climate Risk Perception and Tourist Behavioral Intentions in Greece: A Protection Motivation Theory Approach

## Overview

This repository contains the data, analysis code, and supplementary materials for the paper:

> Agiropoulos, C., Agapitou, C., Zervas, K., & Sampazioti, A. (2026). Climate Risk Perception and Tourist Behavioral Intentions in Greece: A Protection Motivation Theory Approach. *Tourism Economics* (under review).

The study applies Protection Motivation Theory (PMT) to examine tourist behavioral intentions in Greece, combining macro-level secondary data (Eurostat, EFFIS) with micro-level survey data (N=580) analyzed through structural equation modeling.

## Repository Structure

```
.
├── data/
│   ├── raw/                          # Raw data files
│   │   ├── eurostat_arrivals_greece.csv      # Monthly arrivals (Eurostat API)
│   │   ├── eurostat_arrivals_mediterranean.csv  # Competitor countries
│   │   ├── eurostat_nights_dom_for_greece.csv   # Domestic/foreign nights
│   │   ├── effis_fires_greece.csv              # Wildfire data (EFFIS/JRC)
│   │   └── climate_events_greece.csv           # Climate events timeline
│   └── processed/
│       └── survey_pmt_clean.csv               # Analysis-ready survey data (580 obs)
├── scripts/
│   ├── 01_eurostat_data.py           # Eurostat API data acquisition
│   ├── 02_eurostat_extended.py       # Mediterranean competitor data
│   ├── 03_effis_climate_data.py      # EFFIS wildfire data preparation
│   ├── 04_macro_analysis.py          # Macro-level time series analysis
│   ├── 05_combined_macro_figure.py   # Combined arrivals + fires figure
│   ├── 06_survey_preparation.py      # Survey data recoding and PMT mapping
│   ├── 07_sem_analysis.py            # CFA, SEM, hierarchical regression, ordered logit
│   ├── 08_cmb_test.py               # Common method bias testing
│   ├── 09_sem_diagram.py            # SEM path diagram (publication-quality)
│   ├── 10_measurement_diagnostics.py # AVE, CR, HTMT, normality, VIF, SRMR
│   ├── 11_sensitivity_single_item.py # Single-item DV reliability sensitivity
│   ├── 12_alternative_models.py      # Alternative SEMs, bootstrapped mediation
│   ├── 13_vuln_sensitivity.py        # Vulnerability construct sensitivity
│   ├── 14_demand_model.py            # Tourism demand function + WTP monetization
│   └── 15_figure1_panel.py           # Panel figure (arrivals + fires)
├── output/
│   ├── figures/                      # Generated figures
│   └── tables/                       # Generated tables and diagnostics
├── supplementary/
│   └── Climate_Tourism_Survey_Responses_English.xlsx  # Survey instrument
└── requirements.txt                  # Python dependencies
```

## Data Sources

| Source | Dataset | Period | Access |
|--------|---------|--------|--------|
| Eurostat | `tour_occ_arm` (arrivals) | 2018-2024 | [API](https://ec.europa.eu/eurostat/web/main/data/database) |
| Eurostat | `tour_occ_nim` (nights) | 2018-2024 | [API](https://ec.europa.eu/eurostat/web/main/data/database) |
| EFFIS/JRC | Wildfire burned area | 2018-2023 | [report_2023.xlsx](https://effis.jrc.ec.europa.eu/) |
| Primary survey | PMT constructs (N=580) | Jul-Sep 2024 | This repository |

## Requirements

- Python 3.11+
- Dependencies listed in `requirements.txt`

### Installation

```bash
pip install -r requirements.txt
```

Or with `uv`:

```bash
uv sync
```

## Reproducing the Analysis

Scripts are numbered in execution order. To reproduce all results:

```bash
# 1. Data acquisition (Eurostat API — requires internet)
python scripts/01_eurostat_data.py
python scripts/02_eurostat_extended.py
python scripts/03_effis_climate_data.py

# 2. Macro-level analysis
python scripts/04_macro_analysis.py
python scripts/05_combined_macro_figure.py

# 3. Survey data preparation
python scripts/06_survey_preparation.py

# 4. Core analysis
python scripts/07_sem_analysis.py
python scripts/08_cmb_test.py

# 5. Figures
python scripts/09_sem_diagram.py
python scripts/15_figure1_panel.py

# 6. Robustness and diagnostics
python scripts/10_measurement_diagnostics.py
python scripts/11_sensitivity_single_item.py
python scripts/12_alternative_models.py
python scripts/13_vuln_sensitivity.py
python scripts/14_demand_model.py
```

## Key Findings

1. **Macro-micro tension**: Record wildfire severity (136,499 ha burned in 2023) co-occurred with record tourism arrivals (+10.7% YoY), consistent with structural demand inertia.

2. **Full mediation**: Perceived severity is associated with destination choice only through perceived vulnerability (indirect effect = 0.197, 95% CI [0.146, 0.257]).

3. **Avoidance-approach distinction**: Vulnerability is linked to destination avoidance; response efficacy is linked to willingness to pay for sustainable options (OR = 1.87).

4. **Age moderation**: Older tourists (35+) show stronger vulnerability-intention associations than younger cohorts.

## Ethics

This study received ethical approval from the University of Piraeus Ethics Committee. All participants provided informed consent. Data were collected and stored in compliance with the EU General Data Protection Regulation (GDPR). No personally identifiable information is included in the shared data.

## Citation

```bibtex
@article{agiropoulos2026climate,
  title={Climate Risk Perception and Tourist Behavioral Intentions in {Greece}:
         A Protection Motivation Theory Approach},
  author={Agiropoulos, Charalampos and Agapitou, Chrysa and Zervas, Konstantinos
          and Sampazioti, Athanasia},
  journal={Tourism Economics},
  year={2026},
  note={Under review}
}
```

## License

This repository is provided for academic reproducibility purposes. The data and code may be used for non-commercial research with appropriate citation.
