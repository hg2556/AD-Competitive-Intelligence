# V5.0 integrated intelligence upgrade
Requires existing V4.9 repository and workflow. Upload index.html to root, scripts/build_integrated.py to scripts/. Add the following step once after build_fite.py and discover_companies.py and before Save database updates:

```yaml
      - name: Build integrated drug and clinical intelligence
        run: python scripts/build_integrated.py
```

Run Actions manually. Check data/integrated_intelligence.json and data/clinical_results.json. The script checks up to 40 linked NCT records per execution, oldest or missing first; retains prior data on fetch errors. Set AD_RESULTS_LIMIT to 0 to skip API retrieval during offline testing. Inspect source_health and errors. Existing workflow must publish the data directory. Refresh site. No additional API keys required. This does not revalidate curated drug statuses or automatically interpret efficacy, failure mechanisms, or deals. The added views are built from V4.9; preserve any later custom GitHub changes manually. Do not upload locally generated test data.
