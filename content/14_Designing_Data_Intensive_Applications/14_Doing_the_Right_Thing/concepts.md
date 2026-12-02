# Doing the Right Thing

## Predictive analytics and automated decisions

Data systems increasingly make or shape decisions about people: whether a loan is approved, which job applicants a recruiter sees, what insurance premium someone pays, which transactions are blocked as fraud, which content a person is shown. Predictive analytics uses historical data to estimate a person's future behavior and acts on that estimate. When the stakes are low, such as a movie recommendation, mistakes are cheap. When they decide someone's access to credit, housing, work or freedom, mistakes harm real people.

Automated decisions have particular problems. A rejected person often gets no explanation and no way to appeal, because "the model said so" and nobody can say why. Errors are systematic rather than random, so the same person can be rejected by every lender or employer that buys the same vendor score, with no human anywhere who can be persuaded. And probabilistic predictions are applied as if they were certain: a 30% estimated risk becomes a "no" for everyone in that bucket, including the 70% who would have been fine. The EU's GDPR (Article 22) gives people the right not to be subject to solely automated decisions with legal or similarly significant effects, with exceptions, and the EU AI Act (in force since August 2024, with obligations phasing in through 2027) classifies credit scoring and hiring systems as high-risk. In interviews and design reviews, ask who is affected by a prediction, how they can contest it, and what happens when it is wrong.

```python
risk_bucket = 0.30                                  # model: 30% of people like this default
applicants = 1_000
rejected_who_would_repay = round(applicants * (1 - risk_bucket))
print(f"rejecting the whole bucket turns away {rejected_who_would_repay} people who would have repaid")
# Output:
# rejecting the whole bucket turns away 700 people who would have repaid
```

Predictions that decide people's access to credit, work or services must be explainable, contestable and treated as probabilities rather than verdicts.

![Predictive analytics and automated decisions](/content/14_Designing_Data_Intensive_Applications/14_Doing_the_Right_Thing/diagrams/right-thing-1-predictive-analytics-and-automated-decisions.png)

*Source: [`diagrams/right-thing.drawio`](/content/14_Designing_Data_Intensive_Applications/14_Doing_the_Right_Thing/diagrams/right-thing.drawio), page 1.*

## Bias and discrimination

A model learns patterns from historical data, and history contains discrimination. If past hiring favored one group, a model trained to predict "who was hired" will learn to favor that group too. Reuters reported in 2018 that Amazon abandoned an experimental résumé-screening model after finding it penalized résumés mentioning women's organizations. Removing protected attributes such as race or gender from the input does not fix this, because proxies remain: postcode, school, name, browsing patterns and purchase history can correlate strongly with protected characteristics. A model can discriminate without ever seeing the attribute.

Engineers can measure and mitigate some of this. Measure outcomes across groups: selection rates, false-positive and false-negative rates, and calibration. The US EEOC's "four-fifths rule" treats a selection rate for one group below 80% of the highest group's rate as evidence of adverse impact. Different fairness definitions (equal selection rates, equal error rates, equal calibration) usually cannot all hold at once when base rates differ, so choosing one is a value judgment that should be made explicitly and documented, not left to whatever the optimizer produces. Mitigations include auditing training data, adjusting thresholds per group where lawful, removing strong proxies, and keeping humans in the loop for consequential cases. In interviews, mention fairness metrics and proxies whenever a design scores people.

```python
selected = {"group_a": (120, 400), "group_b": (45, 250)}      # (selected, applicants)
rates = {g: s / n for g, (s, n) in selected.items()}
ratio = min(rates.values()) / max(rates.values())
print({g: round(r, 2) for g, r in rates.items()}, "impact ratio", round(ratio, 2),
      "-> adverse impact" if ratio < 0.8 else "-> passes 4/5 rule")
# Output:
# {'group_a': 0.3, 'group_b': 0.18} impact ratio 0.6 -> adverse impact
```

Models trained on historical data reproduce its discrimination, even without protected attributes, so measure outcomes by group and make fairness trade-offs explicitly.

![Bias and discrimination](/content/14_Designing_Data_Intensive_Applications/14_Doing_the_Right_Thing/diagrams/right-thing-2-bias-and-discrimination.png)

*Source: [`diagrams/right-thing.drawio`](/content/14_Designing_Data_Intensive_Applications/14_Doing_the_Right_Thing/diagrams/right-thing.drawio), page 2.*

## Responsibility and accountability

When a person makes a bad decision, there is someone to question, a reason to examine and a path to appeal. When an automated system does, accountability gets diffused: the data scientist built the model, the vendor sold the score, the product manager set the threshold, and the operator just followed the system. "The algorithm decided" becomes a way to avoid responsibility. Errors in data, such as a wrong address or a mistaken criminal record matched to the wrong person, also spread to every system that consumes that data, and the affected person often cannot even find out where the error came from.

Accountability can be designed in. Keep records of which model version, which input data and which threshold produced each decision, so it can be explained and audited later; this is the same lineage and audit thinking as [auditable data systems](#14_Designing_Data_Intensive_Applications/13_A_Philosophy_of_Streaming_Systems/concepts/trust-but-verify-auditing-data-systems). Give people a way to see the data used about them and correct it; GDPR grants rights of access and rectification. Name a human owner for each automated decision system, with authority to override it. Document models with model cards and datasheets that state intended use, known limitations and evaluation results by group. In interviews and reviews, a senior engineer asks "if this decision is wrong, who finds out, and how is it fixed?"

```python
import json
decision_log = []
def decide(applicant_id, features, model_version="credit-v12", threshold=0.42):
    score = 0.37                                          # stand-in for a model call
    decision = {"applicant": applicant_id, "model": model_version, "threshold": threshold,
                "inputs": sorted(features), "score": score, "approved": score < threshold}
    decision_log.append(decision); return decision["approved"]
decide("a-901", {"income_band": 3, "tenure_years": 2})
print(json.dumps(decision_log[0]))
# Output:
# {"applicant": "a-901", "model": "credit-v12", "threshold": 0.42, "inputs": ["income_band", "tenure_years"], "score": 0.37, "approved": true}
```

Automated decisions need named owners, recorded inputs and model versions, and ways for people to see and correct the data used about them.

![Responsibility and accountability](/content/14_Designing_Data_Intensive_Applications/14_Doing_the_Right_Thing/diagrams/right-thing-3-responsibility-and-accountability.png)

*Source: [`diagrams/right-thing.drawio`](/content/14_Designing_Data_Intensive_Applications/14_Doing_the_Right_Thing/diagrams/right-thing.drawio), page 3.*

## Feedback loops

Predictive systems can create self-reinforcing feedback loops, where the system's own output changes the data it learns from next. A predictive policing model sends more patrols to neighborhoods with more recorded crime; more patrols record more crime there; the next model sends even more patrols. A credit system denies someone a loan because of a low score; without credit they cannot build a history, so their score stays low. A recommendation system shows popular items more often; they get more clicks because they were shown; the system concludes they are even more popular, and new items never get a chance.

Feedback loops are hard to see from inside one team, because each step looks locally reasonable and the model's offline metrics may even improve. Systems thinking helps: map how outputs flow back into inputs and ask what happens to the people at the edges after many iterations. Engineering mitigations include reserving some exploration (showing a small random share of items or decisions, as bandit algorithms do), logging the probability with which each decision was made so later training can correct for it (inverse propensity weighting), monitoring outcome distributions over time, and periodically auditing with data the system did not influence. In interviews, raise feedback loops whenever a model's decisions determine what data is collected next.

```python
import random
random.seed(2)
clicks = {"item_a": 6, "item_b": 5}                     # nearly equal at the start
for _ in range(1000):
    shown = max(clicks, key=clicks.get)                 # always show the current leader (no exploration)
    if random.random() < 0.10: clicks[shown] += 1       # both items are equally good (10% CTR)
print(clicks)
# Output:
# {'item_a': 96, 'item_b': 5}
```

When a system's outputs shape its future training data, feedback loops entrench early differences, so add exploration, log decision probabilities and audit with independent data.

![Feedback loops](/content/14_Designing_Data_Intensive_Applications/14_Doing_the_Right_Thing/diagrams/right-thing-4-feedback-loops.png)

*Source: [`diagrams/right-thing.drawio`](/content/14_Designing_Data_Intensive_Applications/14_Doing_the_Right_Thing/diagrams/right-thing.drawio), page 4.*

## Surveillance and tracking

Much of the data collected about people is behavioral tracking: which pages they view, how long they hover, where their phone goes, whom they message, what they buy. Some tracking directly serves the user, such as storing order history so they can reorder. Much of it serves advertisers and data brokers, who combine data from many sources into detailed profiles that the person never sees. Location data sold by brokers has been used to identify individuals at sensitive places, and the US FTC has brought enforcement actions against such sales.

Once it exists, collected data can be used in ways nobody anticipated: subpoenaed, leaked in a breach, sold in an acquisition, or used by a future management with different values. A useful test for engineers is to imagine the dataset in the hands of the least trustworthy party that could plausibly get it. Systems that track every action at fine granularity, indefinitely, linked to a real identity, amount to surveillance infrastructure, whatever their intent. The engineering response is data minimization: collect only what a feature needs, aggregate early, drop or coarsen identifiers, keep raw events for short periods, and avoid joining datasets in ways users would not expect. In interviews, mention minimization and retention limits when you design an analytics pipeline.

```python
raw = {"user_id": "u-5531", "lat": 52.520008, "lon": 13.404954, "ts": "2024-05-01T08:13:52Z", "page": "/pharmacy"}
def minimize(ev):
    return {"region": f"{round(ev['lat'], 1)},{round(ev['lon'], 1)}",   # ~10 km grid, no user id
            "hour": ev["ts"][:13], "page_group": ev["page"].split("/")[1][:3] + "*"}
print(minimize(raw))
# Output:
# {'region': '52.5,13.4', 'hour': '2024-05-01T08', 'page_group': 'pha*'}
```

Behavioral tracking builds detailed profiles that can be misused long after collection, so minimize, coarsen and expire data unless a feature truly needs it.

![Surveillance and tracking](/content/14_Designing_Data_Intensive_Applications/14_Doing_the_Right_Thing/diagrams/right-thing-5-surveillance-and-tracking.png)

*Source: [`diagrams/right-thing.drawio`](/content/14_Designing_Data_Intensive_Applications/14_Doing_the_Right_Thing/diagrams/right-thing.drawio), page 5.*

## Consent and freedom of choice

Companies often justify data collection by saying users consented by accepting the terms of service. That consent is weak. Privacy policies are long and vague, so almost nobody reads them, and even careful readers cannot predict how combined data will be used. Users often have no real choice: declining means not using a service that their employer, school or friends depend on, so the "choice" is between participation and exclusion. Cookie banners designed with dark patterns ("Accept all" as a big button, "Manage options" behind several clicks) push people toward the answer the company wants, which European regulators have repeatedly found unlawful.

Meaningful consent is specific, informed, freely given and as easy to withdraw as to give, which is the GDPR standard. Engineers can make it real. Design consent as data: store what each person agreed to, when and for which purpose, and check it in every pipeline that uses their data. Offer a genuine "reject" with equal prominence. Make the default the privacy-protective choice. Support withdrawal that actually propagates to derived datasets and third parties, which requires knowing where data flows. In interviews, treat consent as a field checked at processing time, not a checkbox at sign-up.

```python
consents = {"u1": {"analytics": True, "ads": False}, "u2": {"analytics": False, "ads": False}}
events = [("u1", "page_view"), ("u2", "page_view"), ("u1", "purchase")]
def pipeline(purpose):                                # each purpose checks consent when it processes data
    return [e for e in events if consents.get(e[0], {}).get(purpose, False)]
print(len(pipeline("analytics")), len(pipeline("ads")))
# Output:
# 2 0
```

Clicking "accept" on terms nobody reads is not meaningful consent, so record purpose-specific consent and enforce it in every pipeline, with easy withdrawal.

![Consent and freedom of choice](/content/14_Designing_Data_Intensive_Applications/14_Doing_the_Right_Thing/diagrams/right-thing-6-consent-and-freedom-of-choice.png)

*Source: [`diagrams/right-thing.drawio`](/content/14_Designing_Data_Intensive_Applications/14_Doing_the_Right_Thing/diagrams/right-thing.drawio), page 6.*

## Privacy and the use of data

Philosopher Helen Nissenbaum describes privacy as contextual integrity: information flows carry norms from the setting where they happen. A lab result flows appropriately from a patient to their doctor and inappropriately from the lab to an employer; a location shared with a friend for one evening should not end up in an advertiser's profile for years. Data systems break these norms when they copy information out of its original context, join it with other sources and reuse it for new purposes, usually without the person knowing.

Engineers have technical tools to protect privacy while still using data. Pseudonymization (replace identifiers with tokens) reduces casual exposure, but it is reversible with a key and weak against linkage. Anonymization is much harder than it looks: researchers re-identified individuals in the anonymized Netflix Prize ratings and AOL search logs, and studies show that a few attributes such as ZIP code, birth date and gender identify most US residents. k-anonymity and its successors make each record indistinguishable from at least k−1 others. Differential privacy adds calibrated noise to aggregate results so no single person's presence can be inferred; the US Census Bureau used it for the 2020 census, and Apple and Google use it for some telemetry. Purpose limitation, retention limits, access controls and encryption complete the picture. In interviews, distinguish pseudonymization from anonymization and mention differential privacy for published statistics.

```python
import random
random.seed(0)
true_count = 128                                      # e.g. users in a small area with some condition
epsilon, sensitivity = 1.0, 1                         # one person changes the count by at most 1
def laplace(scale):                                   # difference of two exponentials is Laplace-distributed
    return random.expovariate(1 / scale) - random.expovariate(1 / scale)
noisy = true_count + laplace(sensitivity / epsilon)
print(round(noisy))                                   # published value: useful in aggregate, deniable per person
# Output:
# 128
```

Privacy is control over context, and protecting it takes minimization, purpose limits and real anonymization techniques such as k-anonymity and differential privacy, not just pseudonyms.

![Privacy and the use of data](/content/14_Designing_Data_Intensive_Applications/14_Doing_the_Right_Thing/diagrams/right-thing-7-privacy-and-the-use-of-data.png)

*Source: [`diagrams/right-thing.drawio`](/content/14_Designing_Data_Intensive_Applications/14_Doing_the_Right_Thing/diagrams/right-thing.drawio), page 7.*

## Data as assets and power

Companies call personal data an asset, and they act accordingly: it is collected, accumulated, valued, and sold or transferred when the company is acquired or goes bankrupt. Data brokers trade profiles in a market most people do not know exists. Because personal data is valuable, there is strong pressure to collect more of it and keep it forever, and the people it describes have no share in that value and little say in its use.

Accumulated data is also power. A company or government that knows detailed facts about millions of people can influence them (targeted persuasion, price discrimination), exclude them, or be compelled by others to hand the data over. That power is unequal: the observer sees the observed, but not the other way around. Data is also a liability: breaches expose it, regulators fine its misuse, and security costs grow with the volume held. Treating every stored personal record as a risk that must justify its continued existence, rather than as an asset to hoard, leads to safer systems. In interviews, retention policies, deletion pipelines and encryption are the concrete forms of that stance.

```python
import datetime as dt
retention = {"raw_clickstream": 30, "orders": 365 * 7, "support_chats": 180}   # days, by data class
today = dt.date(2026, 12, 2)
records = [("raw_clickstream", dt.date(2026, 10, 1)), ("orders", dt.date(2021, 1, 5)), ("support_chats", dt.date(2026, 9, 1))]
expired = [(c, d.isoformat()) for c, d in records if (today - d).days > retention[c]]
print(expired)
# Output:
# [('raw_clickstream', '2026-10-01')]
```

Personal data concentrates value and power with whoever holds it and is also a liability, so set retention limits and delete what you no longer need.

![Data as assets and power](/content/14_Designing_Data_Intensive_Applications/14_Doing_the_Right_Thing/diagrams/right-thing-8-data-as-assets-and-power.png)

*Source: [`diagrams/right-thing.drawio`](/content/14_Designing_Data_Intensive_Applications/14_Doing_the_Right_Thing/diagrams/right-thing.drawio), page 8.*

## Lessons from earlier technology shifts

Previous technological revolutions brought great benefits alongside harms that took decades to recognize and control. Industrialization raised living standards and also brought dangerous working conditions, child labor, and air and water pollution, borne by people who had no say in the decisions. Safeguards such as factory inspections, working-hours laws, food safety standards and environmental regulation came later, often after strong resistance, and are now taken for granted.

The information age is in a similar position. The benefits of data systems are real: better medicine, search, logistics, communication. But some of their costs, including loss of privacy, discriminatory automated decisions, manipulation and the concentration of power, fall on people outside the companies that make the decisions. Economists call such costs externalities, and markets do not price them in without outside pressure. Engineers are in the position that factory engineers once were: they know how the system works and can see the harms before the public does. The lesson is that waiting for regulation is not enough. Practices such as data protection by design, impact assessments before launching risky features, and the option to refuse to build harmful systems are part of professional responsibility, much as safety engineering is in other disciplines.

```text
earlier shift          harm borne by others          safeguard that followed
factories              unsafe work, pollution        labor laws, inspections, environmental law
cars                   crashes, emissions            seat belts, crash tests, emission standards
data systems           surveillance, discrimination  privacy law, impact assessments, audits
```

Like earlier industrial shifts, data systems create costs that fall on people outside the company, and engineers who understand the systems should address those harms before regulation forces them to.

![Lessons from earlier technology shifts](/content/14_Designing_Data_Intensive_Applications/14_Doing_the_Right_Thing/diagrams/right-thing-9-lessons-from-earlier-technology-shifts.png)

*Source: [`diagrams/right-thing.drawio`](/content/14_Designing_Data_Intensive_Applications/14_Doing_the_Right_Thing/diagrams/right-thing.drawio), page 9.*

## Legislation and self-regulation

Data protection law sets minimum rules. The EU's GDPR (2018) requires a lawful basis for processing, purpose limitation, data minimization, storage limitation, rights of access, rectification, erasure and portability, breach notification within 72 hours, and data protection impact assessments for high-risk processing, with fines of up to 4% of worldwide annual turnover. California's CCPA as amended by the CPRA gives rights to know, delete, correct and opt out of the sale or sharing of personal data. Brazil's LGPD, India's DPDP Act (2023) and many others follow similar ideas, and the EU AI Act adds obligations for high-risk AI systems.

Laws are slow, vary by jurisdiction and can be satisfied on paper while missing the point, so self-regulation matters too. Engineering teams can adopt privacy by design: minimize data in schemas, encrypt sensitive fields, set retention on every dataset, build deletion that reaches derived data and backups (for example through crypto-shredding), log access to sensitive data, and review new features for privacy and fairness before launch. Industry codes, such as the ACM Code of Ethics, give a shared vocabulary for raising concerns. Interviewers increasingly ask how a design handles a deletion request or a data residency rule; answer with the concrete mechanisms, not just "we comply with GDPR". See also [data systems, law and society](#14_Designing_Data_Intensive_Applications/01_Trade_Offs_in_Data_Systems_Architecture/concepts/data-systems-law-and-society).

```python
erasure_targets = ["postgres.users", "postgres.orders(pii cols)", "kafka.user-events (crypto-shred key)",
                   "elasticsearch.profiles", "warehouse.dim_customer", "s3 backups (key deleted)"]
def erase(user_id, done=()):
    return [t for t in erasure_targets if t not in done]
print("still to erase:", erase("u-42", done=("postgres.users", "elasticsearch.profiles")))
# Output:
# still to erase: ['postgres.orders(pii cols)', 'kafka.user-events (crypto-shred key)', 'warehouse.dim_customer', 's3 backups (key deleted)']
```

Laws such as GDPR and CCPA set minimum rights and duties, and engineers add privacy by design, retention, deletion pipelines and pre-launch reviews on top.

![Legislation and self-regulation](/content/14_Designing_Data_Intensive_Applications/14_Doing_the_Right_Thing/diagrams/right-thing-10-legislation-and-self-regulation.png)

*Source: [`diagrams/right-thing.drawio`](/content/14_Designing_Data_Intensive_Applications/14_Doing_the_Right_Thing/diagrams/right-thing.drawio), page 10.*

## Summary: an engineer's checklist

Data systems are built to serve people, and they can also harm them. Predictive systems turn probabilities into decisions that affect lives, often without explanation or appeal. Models trained on historical data reproduce discrimination through proxies. Accountability diffuses across teams and vendors, and feedback loops entrench early differences. Tracking builds profiles that can be misused, consent is often not meaningful, and accumulated data concentrates power while being a liability.

Engineers cannot solve all of this alone, but they can make concrete choices: collect less, keep it for shorter periods, enforce consent and purpose at processing time, measure outcomes across groups, log decisions for audit, provide explanations and appeals, add exploration against feedback loops, protect published statistics with aggregation or differential privacy, and build deletion that reaches every derived copy. The people represented by rows in a table should be able to understand and influence what happens to them. In interviews and design reviews, raising one of these points at the right moment is a mark of seniority.

```text
before launch               ask
what do we collect?         minimum needed? retention set? identifiers coarsened?
who is affected?            outcomes measured by group? proxies removed?
what if it is wrong?        explanation, appeal, human override, decision log?
does output feed input?     exploration, propensity logging, independent audits?
can a person leave?         consent enforced, deletion reaches derived data and backups?
```

Treat the people in your data as people: minimize and expire data, measure fairness, keep decisions accountable, and make consent and deletion work end to end.

![Summary: an engineer's checklist](/content/14_Designing_Data_Intensive_Applications/14_Doing_the_Right_Thing/diagrams/right-thing-11-summary-an-engineer-s-checklist.png)

*Source: [`diagrams/right-thing.drawio`](/content/14_Designing_Data_Intensive_Applications/14_Doing_the_Right_Thing/diagrams/right-thing.drawio), page 11.*
