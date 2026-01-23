# ClinicalTrials.gov API Reference

This document explains how PathTrail AI integrates with the ClinicalTrials.gov API.

---

## Overview

PathTrail AI uses the **ClinicalTrials.gov API v2** to fetch real-time clinical trial data. This is a free, public REST API maintained by the National Institutes of Health (NIH).

- **Base URL:** `https://clinicaltrials.gov/api/v2/studies`
- **Documentation:** [ClinicalTrials.gov API Documentation](https://clinicaltrials.gov/data-api/api)
- **Rate Limits:** No authentication required, but be respectful of server resources

---

## API Endpoints Used

### Search Studies

```
GET https://clinicaltrials.gov/api/v2/studies
```

#### Parameters

| Parameter | Type | Description | Example |
|-----------|------|-------------|---------|
| `query.cond` | string | Condition/disease to search | `breast cancer` |
| `query.locn` | string | Location filter | `Boston` |
| `filter.overallStatus` | string | Trial status filter | `RECRUITING,NOT_YET_RECRUITING` |
| `pageSize` | integer | Results per page (max 100) | `50` |
| `format` | string | Response format | `json` |

#### Example Request

```bash
curl "https://clinicaltrials.gov/api/v2/studies?query.cond=breast+cancer&query.locn=Boston&filter.overallStatus=RECRUITING&pageSize=50&format=json"
```

---

## Response Structure

```json
{
  "studies": [
    {
      "protocolSection": {
        "identificationModule": {
          "nctId": "NCT12345678",
          "briefTitle": "Study of Drug X in Breast Cancer"
        },
        "conditionsModule": {
          "conditions": ["Breast Cancer", "HER2-positive"]
        },
        "designModule": {
          "phases": ["PHASE2", "PHASE3"]
        },
        "eligibilityModule": {
          "eligibilityCriteria": "Inclusion Criteria:\n- Age >= 18..."
        },
        "contactsLocationsModule": {
          "locations": [
            {
              "city": "Boston",
              "state": "Massachusetts",
              "country": "United States"
            }
          ]
        }
      }
    }
  ]
}
```

---

## Fields Extracted by PathTrail AI

| Field | Source Path | Usage |
|-------|-------------|-------|
| Trial ID | `identificationModule.nctId` | Unique identifier, URL generation |
| Title | `identificationModule.briefTitle` | Display to user |
| Conditions | `conditionsModule.conditions` | Matching, display |
| Phase | `designModule.phases` | Filtering |
| Eligibility | `eligibilityModule.eligibilityCriteria` | Semantic matching |
| Locations | `contactsLocationsModule.locations` | Location filtering |

---

## Cancer Type Normalization

The API works best with standardized cancer terms. PathTrail AI normalizes complex descriptions:

| User Input | API Query |
|------------|-----------|
| "invasive ductal carcinoma of the breast" | `breast cancer` |
| "non-small cell lung adenocarcinoma" | `lung cancer` |
| "adrenocortical carcinoma" | `adrenocortical carcinoma` |
| "HER2+ metastatic breast cancer" | `breast cancer` |

---

## Status Filters

PathTrail AI only searches for active trials:

| Status | Included | Description |
|--------|----------|-------------|
| `RECRUITING` | ✅ Yes | Currently enrolling patients |
| `NOT_YET_RECRUITING` | ✅ Yes | Approved but not started |
| `COMPLETED` | ❌ No | Trial finished |
| `TERMINATED` | ❌ No | Trial stopped early |
| `WITHDRAWN` | ❌ No | Trial cancelled |

---

## Location Filtering Strategy

1. **First attempt:** Search with location parameter
   ```
   query.locn=Boston
   ```

2. **If no results:** Retry without location, then filter locally
   ```python
   trials = api.search(cancer)  # No location param
   filtered = [t for t in trials if "Boston" in t.location]
   ```

This two-step approach maximizes results while respecting user preferences.

---

## Error Handling

| Error | Cause | Solution |
|-------|-------|----------|
| 400 Bad Request | Invalid query syntax | Simplify cancer type |
| 429 Too Many Requests | Rate limited | Add delay between requests |
| 500 Server Error | API issue | Retry with exponential backoff |
| Empty results | Too specific query | Broaden search terms |

---

## Rate Limiting Best Practices

- Add 100ms delay between consecutive requests
- Cache results for repeated queries
- Use reasonable `pageSize` (50-100)
- Don't make parallel requests

---

## Example Code

```python
import requests

def search_trials(condition, location=None, max_results=50):
    """Search ClinicalTrials.gov API."""
    
    url = "https://clinicaltrials.gov/api/v2/studies"
    
    params = {
        "format": "json",
        "pageSize": max_results,
        "query.cond": condition,
        "filter.overallStatus": "RECRUITING,NOT_YET_RECRUITING"
    }
    
    if location:
        params["query.locn"] = location
    
    response = requests.get(url, params=params, timeout=30)
    response.raise_for_status()
    
    return response.json().get("studies", [])


# Usage
trials = search_trials("breast cancer", location="Boston")
print(f"Found {len(trials)} trials")
```

---

## Additional Resources

- [ClinicalTrials.gov](https://clinicaltrials.gov/)
- [API Documentation](https://clinicaltrials.gov/data-api/api)
- [Study Data Structure](https://clinicaltrials.gov/data-api/about-api/study-data-structure)
- [Field Definitions](https://clinicaltrials.gov/data-api/about-api/csv-download)

---

## Disclaimer

This integration is for educational and research purposes. Always verify trial information directly on ClinicalTrials.gov before making any medical decisions.
