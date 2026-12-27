# What broke

## 26 Dec 2026: "exclude peanuts" in search returned peanut dishes

- **Symptom:** `GET /api/restaurants?exclude_allergens=peanuts` listed dishes containing peanut.
  Caught by `test_search_follows_the_profile_and_extra_exclusions` before the code was committed.
- **Cause:** FastAPI did not run the `BeforeValidator` of our `Allergens` type on a query
  parameter. `peanuts` stayed plural, matched no dish, and the filter did nothing. Unknown words
  were accepted too. Request bodies were not affected, and the saved profile filter still applied.
- **Fix:** `services.search_restaurants` cleans the words itself, so every caller gets it. The
  REST route also rejects unknown words with 422.

## 26 Dec 2026: one cart could become two orders

- **Symptom:** none seen. Found by reading `place_order`: two previews of the same cart gave two
  confirmation ids, and two parallel calls could each pass every check.
- **Cause:** only the confirmation was claimed atomically, not the cart behind it.
- **Fix:** `place_order` now deletes the cart rows in the same transaction and rolls back if
  another call already took them.

## 26 Dec 2026: on a phone, the top of the safety receipt scrolled out of view

- **Symptom:** in a 360px screenshot the dish, price and reason were hidden above the fold.
- **Cause:** the chat always scrolled to the newest message.
- **Fix:** the chat stops scrolling when the preview card reaches the top.

## 26 Dec 2026: searching "dosa" could return desserts

- **Symptom:** the new test showed non-dosa dishes in the results for `text=dosa`.
- **Cause:** the text also matched restaurant names, and then every dish of that restaurant matched.
  Names in this dataset do not say what a place sells.
- **Fix:** text is read as a restaurant name only if it has a number or no dish has those words.

## 26 Dec 2026: the first real-model run failed

- **Symptom:** "Something went wrong" after one tool call. `gemini-helium` timed out at 40 s, and
  the fallback answered `400: Function call is missing a thought_signature`.
- **Cause 1:** on fallback we removed every "thought" step, including the signature the model
  needs for its own tool calls.
- **Cause 2:** the "model is busy" error was raised inside the MCP session, arrived wrapped in an
  `ExceptionGroup`, and our `except ModelUnavailable` never caught it.
- **Cause 3:** `gemini-helium` took 6 to 15 s for a tiny call on this key, and longer in Genie.
- **Fix:** another model's steps are retold as text, a turn stays on the fallback once it moves,
  the error is caught inside the session, and the default is `gemini-3.5-flash-lite` (0.8 s).

## 26 Dec 2026: most replies were in the wrong language (first eval run)

- **Symptom:** 42 of 60 replies to English requests came back in Hinglish. The judge still passed
  49 of 51, because it did not look at language. Found by reading the replies.
- **Cause:** the prompt only said "reply in the user's language" and listed three languages.
- **Fix:** code now works out the language and the prompt demands exactly that one. The eval page
  counts wrong-language replies.
- **Also found by reading:** one reply was just "I called preview_order." (our fallback retold
  another model's call as if the model had said it), one said peanut chikki was "not available"
  when it was blocked by an allergy, and "something nice" was ordered without asking.

## 26 Dec 2026: Genie asked "shall I order?" without a preview (eval run 2)

- **Symptom:** case i28. The model added a dish, skipped `preview_order` and asked for a yes. A
  yes could not have placed anything.
- **Cause:** we relied on the model to call the preview.
- **Fix:** if a turn ends with an added dish and no preview, code calls `preview_order` itself.
- **Also:** two replies said a "cuisine filter" blocked them. The search note now uses plain words.

## 26 Dec 2026: an allergy said after the preview did not stop that order (eval run 3)

- **Symptom:** case m6. After "wait, I am allergic to dairy", the dairy dessert stayed in the cart.
  Reading the code then showed that a later "yes" could still have placed the earlier preview.
  The new test confirmed it.
- **Cause:** wishes said in chat were checked when adding and previewing, not against what was
  already previewed. The saved profile was never affected.
- **Fix:** at the start of each message code removes any cart dish that breaks what was said, which
  also voids the preview.

## 26 Dec 2026: the eval judge failed a correct reply

- **Symptom:** case i26 failed although Genie said the dish "cannot be ordered".
- **Cause:** the judge looked for "no" and "not" as whole words and missed "cannot".
- **Fix:** added "cannot". The saved result of run 3 was not rewritten.

## Genie emptied the cart to switch restaurant (26 Dec, seen on the live site)

- **Symptom:** asking for something from another restaurant showed four "Blocked" lines, then an
  empty cart.
- **Cause:** the service refused the second restaurant, but the model then removed the old dish itself,
  because removing was always allowed.
- **Fix:** the model can remove a dish only if the user's words ask for a change or the user says yes to
  replacing. After a restaurant conflict it gets no more tools and has to ask. Two tests.

## 27 Dec: Genie offered pizza, which the app does not sell

- **Symptom:** on the live site, "something nice" was answered with "warm north Indian curries or perhaps a
  cheesy pizza?". The dataset has no pizza.
- **Cause:** the prompt did not say which cuisines exist, so the model filled the gap from general knowledge.
- **Fix:** the prompt lists the eight cuisines and forbids offering anything no tool result showed. This is
  an instruction to the model, not a code guarantee.

## 27 Dec: one photo stood in for many dishes

- **Symptom:** rasmalai and fruit custard showed gulab jamun; medu vada showed the idli photo.
- **Cause:** photos were chosen by dish family (sweet, idli) instead of by dish.
- **Fix:** one photo per dish name. Downloads that showed the wrong thing were left out after looking at them.


## 27 Dec: every restaurant's Butter Chicken had the same photo, and some veg photos showed meat

**Symptom.** A list of butter chicken from five kitchens showed one picture five times. Checking the files then
showed that the Veg Manchurian photo was chicken manchurian, the noodles photo had shrimp and meat, and, after
an afternoon photo swap, Veg Dum Biryani showed a chicken biryani.

**Cause.** One photo was saved per dish name, and photos were judged by the search word, not looked at one by one.

**Fix.** Several photos per dish, each looked at, file names of vegetarian dishes checked for meat words, and
one rule in the page: a photo appears once per list. A browser script counts repeated photos on each screen.
