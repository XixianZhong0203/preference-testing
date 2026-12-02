# Execution Notes

## Model routing

The initially requested Gemini 3.8 Flash generation endpoint returned HTTP 503 UNAVAILABLE despite listing the model. The user explicitly authorized trying other Gemini and OpenCode Qwen versions. Gemini 3.5 Flash-Lite produced a valid generation and was selected before substantive interaction outcomes were analyzed. Other tested versions' availability diagnostics remain in `results/`.

OpenCode free Qwen routes returned upstream model-unavailable errors. The existing DIC Qwen route initially lacked a credential. The user supplied a credential, which was saved only in an ignored local environment file. The authenticated route returned `Qwen3.8-27B-FP8-reasoning` and was used under the run alias `qwen-internal`. This is not represented as a successful OpenCode-free-pool run. The private base URL and credential are not published.

## Rate-limit recovery

Gemini initially encountered HTTP 429 responses during calibration. Successful cached responses were retained unchanged. Failed requests were resumed with request spacing and bounded transient-error backoff. Previous failed responses and subsequent attempt metadata were preserved. This adjustment changes transport reliability, not roles, candidates, choice parsing, the calibration threshold, or the hypotheses. Counts of logical requests and actual attempts are reported separately.

## Materials

The final pilot uses six movie roles, six risk roles and three controlled shoe-offer cases. There are six distinct movie pairs, four distinct risk pairs and three shoe-offer pairs. These are small exploratory samples. No sample expansion was made after observing a zero-conflict shopping result.

Amazon Fashion's small core was inspected and found to have repeated user-review text and few distinct products. It was not treated as a real cross-brand preference test. Shopping is explicitly a review-informed synthetic extension with researcher-defined attributes and utility weights. The report does not equate that evidence with held-out individual ratings.

