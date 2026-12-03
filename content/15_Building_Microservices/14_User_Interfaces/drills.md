# User Interfaces — Drills

Answer each drill before reading its answer.

## Diagnose the frontend bottleneck

Eight stream-aligned backend teams each finish features in a sprint, but features reach users four to six weeks later. One central web team builds all screens. What is happening, and what would you change?

**Answer**

The central frontend team is a bottleneck: every feature is a hand-off into one shared backlog, so backend work waits for screen work. Move toward stream-aligned teams that own their screens too, split the web frontend so each team can release its pages independently (page-based micro frontends first), and turn the web team into the owners of the design system, shell and tooling, plus an enabling team that coaches others. See [frontend ownership models](#15_Building_Microservices/14_User_Interfaces/concepts/frontend-ownership-models) and [toward stream-aligned teams](#15_Building_Microservices/14_User_Interfaces/concepts/toward-stream-aligned-teams).

## Page or widget?

Choose page-based or widget-based decomposition for: (a) a bank's website with sections for accounts, cards, loans and help; (b) a product page that shows content from catalog, pricing, stock, reviews and recommendations teams.

**Answer**

(a) Page-based: each section belongs to one team, so each team serves its own pages, linked by URLs, with a shared header and design system. (b) Widget-based: several teams share one page, so each ships a widget, with shared dependencies loaded once, independent failure (the page still works if reviews fail) and per-widget performance budgets. See [page-based decomposition](#15_Building_Microservices/14_User_Interfaces/concepts/page-based-decomposition) and [widget-based decomposition](#15_Building_Microservices/14_User_Interfaces/concepts/widget-based-decomposition).

## Fix the coupled widgets

The size picker widget imports the price box widget's module and calls `priceBox.update(sku)` directly. When the pricing team refactored their widget, the size picker broke in production. How should the widgets communicate?

**Answer**

Through a documented browser event, not a direct import: the size picker dispatches `size-selected` with `{ sku }` in its detail, and the price box listens for it. The event name and payload are a contract owned by the team that emits it, versioned like any other interface, so either widget can change internally without breaking the other. See [communication between widgets and when to use them](#15_Building_Microservices/14_User_Interfaces/concepts/communication-between-widgets-and-when-to-use-them).

## Gateway or BFFs?

An organization has a web team, an iOS team, an Android team and a partner-API team. A platform team owns one aggregating gateway for all of them, and has a backlog of 60 screen-specific requests. What do you propose?

**Answer**

Replace the central aggregation with backends for frontends owned by each client team: a web BFF, a mobile BFF (or one per platform if the iOS and Android experiences or teams differ) and the partner API owned by its team. Keep the platform team on edge infrastructure (TLS, routing, rate limits) with self-service configuration. Business rules stay in the downstream services. See [central aggregating gateway](#15_Building_Microservices/14_User_Interfaces/concepts/central-aggregating-gateway) and [backend for frontend](#15_Building_Microservices/14_User_Interfaces/concepts/backend-for-frontend).

## Spot logic in the wrong place

Both the web BFF and the mobile BFF calculate "free shipping if the cart total is at least 50 EUR and the customer is not in a remote region". The marketing team changed the threshold to 40 EUR; the web shows the new rule and the app shows the old one. Fix the design.

**Answer**

The rule is business logic duplicated in two BFFs. Move it into a downstream service (for example `shipping` exposing `GET /quotes` or a `free_shipping` flag on the cart), so both BFFs ask the same source and the rule changes in one place. BFFs should aggregate and shape, not decide. See [how many BFFs, reuse and desktop web](#15_Building_Microservices/14_User_Interfaces/concepts/how-many-bffs-reuse-and-desktop-web).

## Plan for old app versions

You want to remove a field from the API that your mobile app reads. Store analytics show these active versions. Can you remove it now?

```python
installs = {"6.2": 0.61, "6.1": 0.25, "5.8": 0.10, "5.3": 0.04}   # 5.x reads the field
print(f"{sum(s for v, s in installs.items() if v.startswith('5.')):.0%} of users still need the field")
# Output:
# 14% of users still need the field
```

**Answer**

No: 14% of active users run versions that read the field and would break. Keep the field (or keep it in the BFF's response for old versions), push users to upgrade with an in-app prompt or a minimum-supported-version check, and remove the field when usage of old versions falls below an agreed threshold. Mobile constraints make backward compatibility of app-facing APIs especially important. See [constraints](#15_Building_Microservices/14_User_Interfaces/concepts/constraints).

## When GraphQL helps

Three clients (a smartwatch app, a mobile app and an internal support console) need very different subsets of order, shipment and customer data. Would you build three BFFs or a GraphQL layer, and what would you need to control?

**Answer**

Either can work; a GraphQL layer fits well because each client can query exactly the fields it needs from one schema, especially if the clients are owned by different teams and change often. Federate the schema so domain teams own their subgraphs. Control query cost (depth and complexity limits, persisted queries for the mobile and watch apps), batch resolvers to avoid N+1 calls, and plan caching by object ID. BFFs are simpler if each client has one team and few screens. See [GraphQL for user interfaces](#15_Building_Microservices/14_User_Interfaces/concepts/graphql-for-user-interfaces).

## Keep it consistent

Five teams now own their own pages. Users complain that buttons, error messages and date formats look different across the site. What do you introduce?

**Answer**

A shared design system: documented components, design tokens (colors, spacing, typography), content guidelines (error messages, date and currency formats) and accessibility rules, published as a versioned package and maintained by a small design-system team, with a shared header and navigation. Add visual regression tests and an accessibility check to each team's pipeline. See [toward stream-aligned teams](#15_Building_Microservices/14_User_Interfaces/concepts/toward-stream-aligned-teams).
