# What broke

## 26 Dec 2026: "exclude peanuts" in search returned peanut dishes

- **Symptom:** `GET /api/restaurants?exclude_allergens=peanuts` listed dishes containing peanut.
  Caught by `test_search_follows_the_profile_and_extra_exclusions` before the code was committed.
- **Cause:** FastAPI did not run the `BeforeValidator` of our `Allergens` type on a query
  parameter. `peanuts` stayed plural, matched no dish, and the filter did nothing. Unknown words
  were accepted too. Request bodies were not affected, and the saved profile filter still applied.
- **Fix:** `services.search_restaurants` cleans the words itself, so every caller gets it. The
  REST route also rejects unknown words with 422.
