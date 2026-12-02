# Doing the Right Thing

The people described by data are affected by what systems do with it. This topic covers automated decisions, bias, accountability, feedback loops, tracking, consent, privacy, data as power, and the law, each with concrete engineering responses.

## Key points

- **Predictive analytics** — probabilities become decisions about people; provide explanations and appeals.
- **Bias** — history and proxies carry discrimination; measure outcomes by group; fairness definitions conflict.
- **Accountability** — named owners, decision logs, access and correction rights, model documentation.
- **Feedback loops** — outputs shape future training data; explore, log propensities, audit independently.
- **Surveillance** — tracking builds profiles that outlive their purpose; minimize and expire.
- **Consent** — specific, informed, freely given, easy to withdraw; enforced in pipelines.
- **Privacy** — contextual integrity; pseudonyms are not anonymity; k-anonymity and differential privacy.
- **Data as power** — value and leverage for the holder, risk for everyone; retention and deletion.
- **Earlier technology shifts** — externalized harms were regulated late; engineers can act earlier.
- **Law and self-regulation** — GDPR, CCPA/CPRA, AI Act; privacy by design and pre-launch reviews.

## Example

Generalize quasi-identifiers until every group has at least k members:

```python
from collections import Counter
rows = [("1987-03-02", "02139", "F"), ("1987-11-20", "02138", "F"), ("1990-01-15", "02139", "M"),
        ("1990-06-30", "02134", "M"), ("1987-07-07", "02135", "F")]
generalized = [(dob[:4], zip_[:3] + "**", g) for dob, zip_, g in rows]
groups = Counter(generalized)
print(min(groups.values()), dict(groups))
# Output:
# 2 {('1987', '021**', 'F'): 3, ('1990', '021**', 'M'): 2}
```

Full birth date and 5-digit ZIP made each row unique; birth year and a 3-digit ZIP make the dataset 2-anonymous.

## Prerequisites

- [Topic 1](#14_Designing_Data_Intensive_Applications/01_Trade_Offs_in_Data_Systems_Architecture): data systems, law and society.
- [Topic 13](#14_Designing_Data_Intensive_Applications/13_A_Philosophy_of_Streaming_Systems): auditability and derived data.
- Basic statistics: rates, percentages and base rates.
