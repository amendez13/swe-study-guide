# Doing the Right Thing — Drills

Answer each drill before reading its answer.

## Check for adverse impact

A screening model advanced 180 of 600 applicants from group X and 60 of 300 from group Y. Does it pass the four-fifths rule?

```python
rate_x, rate_y = 180 / 600, 60 / 300
print(round(rate_x, 2), round(rate_y, 2), round(rate_y / rate_x, 2))
# Output:
# 0.3 0.2 0.67
```

**Answer**

No. Group Y's selection rate (20%) is 67% of group X's (30%), below the 80% threshold, which signals possible adverse impact. Investigate which features drive the gap (proxies such as postcode or school), check error rates by group, and involve legal and HR before the model is used. See [bias and discrimination](#14_Designing_Data_Intensive_Applications/14_Doing_the_Right_Thing/concepts/bias-and-discrimination).

## Spot the proxy

A lender removes race and gender from a credit model's inputs. The model still uses ZIP code, first name, and the time of day applications are submitted. What is the risk?

**Answer**

These features can act as proxies: ZIP code correlates with race in many places because of historical segregation, first names correlate with gender and ethnicity, and submission time can correlate with shift work and income. The model can reproduce discrimination without seeing protected attributes. Measure outcomes by group, drop or coarsen strong proxies, and justify every remaining feature by its relevance to repayment. See [bias and discrimination](#14_Designing_Data_Intensive_Applications/14_Doing_the_Right_Thing/concepts/bias-and-discrimination).

## Break the loop

A job board ranks postings by past click-through rate. New postings start at the bottom, get few views and stay there. Propose two changes.

**Answer**

(1) Add exploration: reserve a small share of impressions, say 5%, for new or low-exposure postings, or use a bandit algorithm such as Thompson sampling that accounts for uncertainty. (2) Rank by click rate per impression with a prior or confidence adjustment rather than by raw clicks, and log the probability each posting was shown so training can correct for exposure bias. Monitor the share of clicks going to new postings over time. See [feedback loops](#14_Designing_Data_Intensive_Applications/14_Doing_the_Right_Thing/concepts/feedback-loops).

## Make the decision contestable

An insurer's model sets premiums automatically. Customers complain they cannot learn why their premium rose. What should the system record and offer?

**Answer**

Record for each decision the model version, the input features and their values, the score and the rule that turned it into a premium. Offer an explanation of the main factors in plain language, a way to see and correct the input data, and a route to human review. Under GDPR Article 22, solely automated decisions with significant effects require safeguards, including the right to human intervention and to contest the decision. See [responsibility and accountability](#14_Designing_Data_Intensive_Applications/14_Doing_the_Right_Thing/concepts/responsibility-and-accountability) and [predictive analytics and automated decisions](#14_Designing_Data_Intensive_Applications/14_Doing_the_Right_Thing/concepts/predictive-analytics-and-automated-decisions).

## Minimize the analytics event

A product analytics SDK sends `user_email`, precise GPS coordinates, the full URL including query strings and a device fingerprint with every tap. The team wants "taps per screen per day by country". Rewrite the event.

**Answer**

Send `screen` (route name without parameters), a day or hour bucket, a country derived server-side from the IP address and then discarded, and a random per-install ID that rotates periodically if unique counts are needed. Drop email, GPS, the full URL and the fingerprint. Set a short retention on raw events and keep only the aggregates. See [surveillance and tracking](#14_Designing_Data_Intensive_Applications/14_Doing_the_Right_Thing/concepts/surveillance-and-tracking).

## Is this anonymous?

A team publishes a "de-identified" dataset of hospital visits with names removed but full birth date, 5-digit ZIP code, gender and visit date kept. Is it anonymous?

**Answer**

No. Birth date, ZIP code and gender together uniquely identify a large majority of US residents, so records can be re-identified by joining with public data such as voter rolls. Generalize the quasi-identifiers (birth year, 3-digit ZIP, month of visit) until each combination covers at least k people, or publish only aggregates with differential privacy. See [privacy and the use of data](#14_Designing_Data_Intensive_Applications/14_Doing_the_Right_Thing/concepts/privacy-and-the-use-of-data).

## Build the erasure pipeline

A user requests deletion. Their data lives in Postgres, a Kafka topic retained for a year, an Elasticsearch index, a warehouse and nightly backups kept for 35 days. Design the deletion so it reaches all of them.

**Answer**

Publish a `user-erasure-requested` event. Each owning service consumes it and deletes or anonymizes its own copy: Postgres rows, the Elasticsearch document, warehouse rows through a scheduled job. For the Kafka topic and backups, use crypto-shredding: personal fields were encrypted with a per-user key, which is now deleted, so the remaining bytes are unreadable. Track completion per system, keep a minimal record that the erasure happened, and confirm within the legal deadline (one month under GDPR, extendable). See [legislation and self-regulation](#14_Designing_Data_Intensive_Applications/14_Doing_the_Right_Thing/concepts/legislation-and-self-regulation).

## Real consent?

A cookie banner shows a large green "Accept all" button and a small grey "Settings" link that leads to 40 toggles, all on by default. Evaluate it and propose a fix.

**Answer**

It is not freely given or informed consent: rejecting is much harder than accepting, and pre-ticked toggles are not consent under GDPR (the Court of Justice of the EU said so in the Planet49 case, 2019). Show "Reject all" with equal prominence next to "Accept all", default every non-essential purpose to off, store the choice per purpose with a timestamp, and enforce it in the tracking pipeline. Withdrawal must be as easy as giving consent. See [consent and freedom of choice](#14_Designing_Data_Intensive_Applications/14_Doing_the_Right_Thing/concepts/consent-and-freedom-of-choice).
