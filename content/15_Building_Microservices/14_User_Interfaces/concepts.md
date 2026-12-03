# User Interfaces

## Toward digital: many interfaces, one set of capabilities

Most organizations no longer have one website as their only interface. The same capabilities, such as browsing products, paying or tracking a delivery, are reached through a web app, iOS and Android apps, partner APIs, voice assistants, in-store kiosks and internal tools. Each channel has different constraints: screen size, network quality, release process and the data it needs.

Microservices fit this well when services expose business capabilities rather than screens. A `tracking` service that answers "where is shipment 123?" can serve every channel; a service shaped around one web page cannot. The challenge moves to the edge: how to combine capabilities from many services into each interface, efficiently and without creating a new bottleneck team or component. The rest of this topic covers how teams own user interfaces, how to split the frontend itself, and the patterns for aggregating backend calls (central gateways, backends for frontends and GraphQL). In interviews, start by listing the channels and their constraints before choosing an aggregation pattern.

```text
channel            constraint                              typical need
-----------------  --------------------------------------  --------------------------------
web (desktop)      large screen, fast network              rich pages, many widgets
mobile app         slow networks, battery, store releases  few round trips, small payloads
partner API        external developers, stability          versioned, documented contract
kiosk / voice      narrow interaction                      one or two capabilities only
```

Organizations reach the same business capabilities through many channels, so services should expose capabilities, and aggregation for each channel happens at the edge.

![Toward digital: many interfaces, one set of capabilities](/content/15_Building_Microservices/14_User_Interfaces/diagrams/user-interfaces-1-toward-digital-many-interfaces-one-set-of.png)

*Source: [`diagrams/user-interfaces.drawio`](/content/15_Building_Microservices/14_User_Interfaces/diagrams/user-interfaces.drawio), page 1.*

## Frontend ownership models

Who owns the user interface? A common model is a dedicated frontend team (or one web team and one mobile team) that builds all screens, calling APIs that backend teams provide. It forms for good reasons: frontend skills are specialized, UI consistency is easier with one team, the tooling is different, and historically user interfaces were one deployable application anyway.

The cost appears with microservices. A feature such as "let customers choose a delivery slot" needs a backend change in `delivery` and a screen change in the frontend, owned by different teams with different backlogs. Every feature becomes a hand-off, and the frontend team becomes a bottleneck for all business areas at once, much like a central DBA team in a layered organization. Its members also become distant from the business domains they build screens for. In interviews, recognize this as a layered split at the organizational level, and weigh the real benefits of a dedicated team (deep UI expertise, consistency) against the cost of cross-team coordination for every feature.

```python
features = ["delivery slots", "gift cards", "saved searches", "loyalty badges"]
backend_owner = {"delivery slots": "team-delivery", "gift cards": "team-payments",
                 "saved searches": "team-search", "loyalty badges": "team-loyalty"}
frontend_owner = "team-web"
handoffs = [(backend_owner[f], frontend_owner) for f in features]
print(len(handoffs), "features, all queued on", frontend_owner)
# Output:
# 4 features, all queued on team-web
```

A dedicated frontend team brings UI expertise and consistency but turns every feature into a hand-off and becomes a bottleneck across domains.

![Frontend ownership models](/content/15_Building_Microservices/14_User_Interfaces/diagrams/user-interfaces-2-frontend-ownership-models.png)

*Source: [`diagrams/user-interfaces.drawio`](/content/15_Building_Microservices/14_User_Interfaces/diagrams/user-interfaces.drawio), page 2.*

## Toward stream-aligned teams

The alternative is stream-aligned teams that own a business area end to end, including its user interface: the delivery team builds both the delivery service and the delivery-slot screens. Features flow without hand-offs, and the team understands its users. This works best when the frontend can be split along the same lines (micro frontends, covered next) so the team can ship its part independently.

Three concerns must be addressed. Sharing specialists: there may not be enough experienced frontend, UX or accessibility people for every team, so specialists can rotate between teams, coach, or form an enabling team that helps others (topic 15). Ensuring consistency: users should not notice which team built which part, so invest in a shared design system with documented components, tokens for colors and spacing, and accessibility rules, maintained by a platform or design-system team. Working through technical challenges: shared frontend build tooling, performance budgets and dependency management need someone to own them. In interviews, propose stream-aligned ownership with a design system and an enabling team, rather than a central frontend team.

```text
concern                 approach
----------------------  ------------------------------------------------------------
not enough specialists  rotate specialists, enabling team, pairing and coaching
visual consistency      shared design system (components, tokens, accessibility rules)
shared tooling          platform team owns build, performance budgets, shell app
```

Stream-aligned teams can own their user interface end to end if specialists are shared, a design system keeps the experience consistent, and shared tooling has an owner.

![Toward stream-aligned teams](/content/15_Building_Microservices/14_User_Interfaces/diagrams/user-interfaces-3-toward-stream-aligned-teams.png)

*Source: [`diagrams/user-interfaces.drawio`](/content/15_Building_Microservices/14_User_Interfaces/diagrams/user-interfaces.drawio), page 3.*

## Monolithic frontend

A monolithic frontend is one application, such as a single React or Angular single-page app or one mobile app, that contains all screens and calls many backend services. It is the most common model, and often the right one. One codebase means one build, consistent behavior and easy reuse of components, and the tooling (bundlers, routers, state management) assumes it.

The problems come with scale and team structure. If many teams change one frontend, they get the same delivery contention a monolithic backend causes: merge conflicts, a shared release train and one team's bug blocking everyone's release. And if one dedicated team owns it, it becomes the bottleneck described earlier. A monolithic frontend works well when one team owns it, or when the teams contributing to it are few and coordinate well, for example in a small company or when the UI is not where most change happens. It also suits mobile apps, where store releases make splitting harder. In interviews, do not assume micro frontends are better; say what problem the split would solve.

```python
contributors = {"monolithic SPA": ["team-web"], "shared SPA": ["team-search", "team-pay", "team-delivery", "team-loyalty"]}
for app, teams in contributors.items():
    risk = "low contention" if len(teams) <= 2 else "release train and merge contention"
    print(f"{app}: {len(teams)} team(s) -> {risk}")
# Output:
# monolithic SPA: 1 team(s) -> low contention
# shared SPA: 4 team(s) -> release train and merge contention
```

A monolithic frontend is simple and consistent and suits one owning team, but many teams sharing it brings the same contention as a backend monolith.

![Monolithic frontend](/content/15_Building_Microservices/14_User_Interfaces/diagrams/user-interfaces-4-monolithic-frontend.png)

*Source: [`diagrams/user-interfaces.drawio`](/content/15_Building_Microservices/14_User_Interfaces/diagrams/user-interfaces.drawio), page 4.*

## Micro frontends

Micro frontends apply microservice ideas to the user interface: the frontend is split into parts that different teams build, test and deploy independently, and that are composed into one experience for the user. A team owning search ships the search page or widget on its own schedule, without a joint release.

Implementation options differ by where composition happens. On the server or at the edge, pages or fragments are assembled before they reach the browser (server-side includes, edge workers, frameworks that stitch fragments). In the browser, a shell application loads parts at runtime, for example through Webpack Module Federation, the single-spa framework, or Web Components that each team publishes. At build time, parts are published as packages and bundled together, which is simpler but brings back a shared release. Use micro frontends when several teams need to change the user interface independently and the coordination cost of a shared frontend is real. They add costs: more complex tooling, risk of duplicated libraries and larger downloads, and the work of keeping a consistent look. In interviews, name where composition happens and how you keep bundle sizes and consistency under control.

```text
composition point    examples                                 independent deploy?
-------------------  ---------------------------------------  -------------------
build time           npm packages bundled by the shell        no (shared release)
server / edge        fragments stitched by server or CDN      yes
browser (runtime)    Module Federation, single-spa, Web Components  yes
```

Micro frontends let teams build and deploy parts of one user interface independently, composed at the server, the edge or in the browser.

![Micro frontends](/content/15_Building_Microservices/14_User_Interfaces/diagrams/user-interfaces-5-micro-frontends.png)

*Source: [`diagrams/user-interfaces.drawio`](/content/15_Building_Microservices/14_User_Interfaces/diagrams/user-interfaces.drawio), page 5.*

## Page-based decomposition

The simplest micro frontend pattern splits by page: each team owns whole pages or sections of the site, served as separate applications, and plain hyperlinks connect them. `/search/*` is served by the search team's app, `/account/*` by the accounts team's app, and a reverse proxy or CDN routes paths to the right app. The web was built this way long before single-page apps.

It is easy to understand, gives strong isolation and needs no special framework: each page can even use a different technology. Navigation between sections is a full page load, which modern browsers and good caching make fast. The main work is consistency: shared headers, footers, navigation and styling, usually through a design system and a small shared header component or edge-side include. Page-based decomposition fits websites where most pages belong to one business area, such as content sites, many e-commerce sites and account portals. It fits poorly when one page shows several teams' features side by side. In interviews, propose page-based splitting first for websites; it is often enough.

```python
routes = {"/search": "search-web", "/account": "accounts-web", "/checkout": "checkout-web"}

def route(path):
    prefix = "/" + path.split("?")[0].strip("/").split("/")[0]
    return routes.get(prefix, "home-web")

print([route(p) for p in ("/search?q=tea", "/account/orders", "/checkout/pay", "/")])
# Output:
# ['search-web', 'accounts-web', 'checkout-web', 'home-web']
```

Page-based decomposition gives each team whole pages served by its own app and linked by URLs, which is simple and robust for most websites.

![Page-based decomposition](/content/15_Building_Microservices/14_User_Interfaces/diagrams/user-interfaces-6-page-based-decomposition.png)

*Source: [`diagrams/user-interfaces.drawio`](/content/15_Building_Microservices/14_User_Interfaces/diagrams/user-interfaces.drawio), page 6.*

## Widget-based decomposition

Widget-based decomposition lets several teams contribute parts of the same page: a product page might show the catalog team's description, the pricing team's price box, the reviews team's ratings and the recommendations team's carousel. Each widget is built and deployed by its team and composed into the page, by server-side or edge composition, or in the browser with Web Components or Module Federation.

Dependencies are the hard part. If each widget bundles its own copy of React or a charting library, the page becomes heavy and slow, so teams agree on shared dependencies loaded once (Module Federation's shared modules, import maps), with version policies. Mismatched versions can still break things. Each widget should also fail independently: if the reviews widget fails to load, the rest of the page must still work, which mirrors graceful degradation on the backend. Performance needs a budget per widget, because one heavy widget slows the whole page. In interviews, mention shared dependencies, failure isolation and performance budgets when proposing widgets.

```python
widgets = {"description": 18, "price-box": 12, "reviews": 45, "recommendations": 60}   # KB each
shared_framework_kb = 45
bundled_separately = sum(widgets.values()) + shared_framework_kb * len(widgets)
shared_once = sum(widgets.values()) + shared_framework_kb
print(f"each widget bundles the framework: {bundled_separately} KB; shared once: {shared_once} KB")
# Output:
# each widget bundles the framework: 315 KB; shared once: 180 KB
```

Widget-based decomposition lets several teams share one page, which requires shared dependencies, independent failure and per-widget performance budgets.

![Widget-based decomposition](/content/15_Building_Microservices/14_User_Interfaces/diagrams/user-interfaces-7-widget-based-decomposition.png)

*Source: [`diagrams/user-interfaces.drawio`](/content/15_Building_Microservices/14_User_Interfaces/diagrams/user-interfaces.drawio), page 7.*

## Communication between widgets and when to use them

Widgets on the same page sometimes need to react to each other: when the user picks a size in the product-options widget, the price box should update. Direct calls between widgets couple them, so prefer loose, event-based communication inside the page. In browsers, a widget can dispatch a `CustomEvent` (for example `size-selected` with the SKU in its detail) on the window or a shared element, and other widgets listen for it. Treat these events as a contract: name them, document their payloads and version them like backend events. Shared URL state, such as query parameters, is another simple channel.

Use widget-based decomposition when one page really combines several teams' capabilities and those teams need to release independently, as on rich product or dashboard pages. Avoid it when one team owns most of the page; a page-based split or a monolithic frontend is simpler. In interviews, describe how widgets communicate without importing each other, and say what happens if an event's payload changes.

```javascript
// Illustrative browser code: two widgets talk through a DOM event, not direct imports
window.dispatchEvent(new CustomEvent("size-selected", { detail: { sku: "TSHIRT-M" } }));

window.addEventListener("size-selected", (event) => {
  priceBox.refresh(event.detail.sku);   // the price box reacts; it never imports the options widget
});
```

Widgets on one page should communicate through documented browser events rather than direct calls, and the pattern is worth it only when several teams share a page.

![Communication between widgets and when to use them](/content/15_Building_Microservices/14_User_Interfaces/diagrams/user-interfaces-8-communication-between-widgets-and-when-to-use.png)

*Source: [`diagrams/user-interfaces.drawio`](/content/15_Building_Microservices/14_User_Interfaces/diagrams/user-interfaces.drawio), page 8.*

## Constraints

Not every interface can be split or changed freely. Native mobile apps are released through app stores, with review times and users who update slowly, so old app versions keep calling your APIs for months or years. That makes backward compatibility of the APIs behind the app critical, limits how fast teams can change what the app does, and makes splitting the app itself into independently released parts hard (some companies use server-driven UI to change screens without app releases). Devices and networks also constrain design: mobile users on slow networks need few round trips and small payloads.

Other constraints include accessibility requirements, regulatory text that must appear consistently, and third-party channels that you do not control at all, such as partner integrations or voice assistants. These constraints often decide the backend aggregation pattern: an app that cannot make 12 calls per screen needs an aggregation layer that makes them on its behalf. In interviews, ask which client versions must still be supported and how long, and design the API's compatibility policy accordingly.

```python
active_installs = {"8.14": 0.52, "8.13": 0.27, "8.10": 0.12, "7.9": 0.09}   # share of mobile users
oldest_supported = "8.10"
def ver(v): return tuple(map(int, v.split(".")))
still_calling_old_api = sum(s for v, s in active_installs.items() if ver(v) < ver(oldest_supported))
print(f"{still_calling_old_api:.0%} of users would break if the old API is removed")
# Output:
# 9% of users would break if the old API is removed
```

Mobile store releases, slow updates, device limits and channels you do not control constrain how far user interfaces can be split and how fast APIs can change.

![Constraints](/content/15_Building_Microservices/14_User_Interfaces/diagrams/user-interfaces-9-constraints.png)

*Source: [`diagrams/user-interfaces.drawio`](/content/15_Building_Microservices/14_User_Interfaces/diagrams/user-interfaces.drawio), page 9.*

## Central aggregating gateway

A central aggregating gateway is one backend component that sits between all user interfaces and the microservices, combining several service calls into one response per screen: the mobile app calls `GET /screens/order-details/123`, and the gateway calls `orders`, `shipping` and `payments`, then returns one tailored payload. It reduces round trips for clients and hides service boundaries from them.

Ownership is the first problem. If a separate team owns the gateway, every new feature needs a change there, so that team becomes a bottleneck again, just like a central frontend team. Different types of user interface make it worse: web, iOS, Android and partner APIs want different payloads and change at different speeds, so one gateway accumulates special cases for all of them, and a change for one client risks breaking another. The gateway's code grows into a central, shared, frequently changed component. In interviews, recognize these forces and explain that aggregation itself is useful; the problem is centralizing it for every client in one component owned by one team.

```python
gateway_endpoints = {
    "order-details": {"web": ["orders", "shipping", "payments", "reviews"],
                      "ios": ["orders", "shipping"], "android": ["orders", "shipping", "payments"],
                      "partner": ["orders"]},
}
variants = gateway_endpoints["order-details"]
print(len(variants), "client variants in one endpoint, owned by one team:", list(variants))
# Output:
# 4 client variants in one endpoint, owned by one team: ['web', 'ios', 'android', 'partner']
```

A central aggregating gateway saves clients round trips, but serving every interface from one component owned by one team creates a bottleneck and tangled special cases.

![Central aggregating gateway](/content/15_Building_Microservices/14_User_Interfaces/diagrams/user-interfaces-10-central-aggregating-gateway.png)

*Source: [`diagrams/user-interfaces.drawio`](/content/15_Building_Microservices/14_User_Interfaces/diagrams/user-interfaces.drawio), page 10.*

## Central gateways: multiple concerns and when to use them

Central gateways also tend to collect concerns that do not belong together. Aggregation and response shaping are application logic; API keys, rate limiting, TLS termination and routing are edge infrastructure (topic 5). When one component does both, it gets both kinds of change and both kinds of risk: a routing rule change can break a screen, and a screen change needs the infrastructure team's review. Gateways that also start holding business rules (discounts, eligibility checks) become a hidden monolith.

A central aggregating gateway can still be the right choice: when one team owns both the user interface and the gateway, when there is only one kind of client, or in a small organization where a single team does most frontend work anyway. In that case keep it thin: call services, combine results, shape responses, and leave business rules in the services. Separate edge infrastructure (an off-the-shelf API gateway) from aggregation logic. In interviews, say who owns the gateway, what logic is allowed in it and when you would split it per client.

```text
belongs in edge infrastructure      belongs in aggregation code     belongs in services
----------------------------------  ------------------------------  ----------------------------
TLS, routing, API keys, rate limits  fan-out calls, merge, reshape   prices, discounts, eligibility
```

Keep a central gateway thin and limited to aggregation, separate it from edge infrastructure, and use it only when one team or one client type makes centralization cheap.

![Central gateways: multiple concerns and when to use them](/content/15_Building_Microservices/14_User_Interfaces/diagrams/user-interfaces-11-central-gateways-multiple-concerns-and-when-to.png)

*Source: [`diagrams/user-interfaces.drawio`](/content/15_Building_Microservices/14_User_Interfaces/diagrams/user-interfaces.drawio), page 11.*

## Backend for frontend

A backend for frontend (BFF), a pattern that emerged at SoundCloud around 2015, is an aggregation backend dedicated to one user interface and owned by the team that owns that interface. The iOS team owns the iOS BFF, the web team owns the web BFF. Each BFF calls the downstream services and returns exactly what its client's screens need, in the shape and size that suit it.

Because the BFF and its client are owned and released by the same team, changes to a screen and its backend ship together without negotiating with a gateway team, and other clients are unaffected. The BFF can handle client-specific concerns such as different payload sizes, pagination styles or session handling, and it can call services in parallel to keep latency low. It must stay thin: business rules belong in the downstream services, or they will be duplicated across BFFs and drift. Each BFF also needs the same resilience patterns as any service: time-outs, fallbacks for optional data, and caching. In interviews, describe the ownership model as the key benefit, not the technology.

```python
import asyncio

async def fetch(service, ms, data):
    await asyncio.sleep(ms / 1000); return data

async def ios_order_screen(order_id):                 # the iOS team's BFF
    order, shipment = await asyncio.gather(
        fetch("orders", 40, {"id": order_id, "total_cents": 4200, "lines": 3}),
        fetch("shipping", 60, {"eta": "2026-12-06", "carrier": "dpd"}))
    return {"id": order["id"], "total": order["total_cents"] / 100, "eta": shipment["eta"]}   # small payload

print(asyncio.run(ios_order_screen("o-9")))
# Output:
# {'id': 'o-9', 'total': 42.0, 'eta': '2026-12-06'}
```

A backend for frontend is an aggregation layer for one user interface, owned by that interface's team, so screens and their backend change together.

![Backend for frontend](/content/15_Building_Microservices/14_User_Interfaces/diagrams/user-interfaces-12-backend-for-frontend.png)

*Source: [`diagrams/user-interfaces.drawio`](/content/15_Building_Microservices/14_User_Interfaces/diagrams/user-interfaces.drawio), page 12.*

## How many BFFs, reuse and desktop web

How many BFFs? A common rule is one per user experience, which usually means one per client type owned by a distinct team: iOS and Android may share one BFF if one team builds both apps or the experiences are the same, and need two if different teams own them and they diverge. Too many BFFs means duplicated aggregation; too few recreates the central gateway's problems.

Reuse between BFFs needs care. Some duplication of aggregation code is acceptable and keeps teams independent. When the same logic appears in several BFFs, it is often business logic that should move into a downstream service (or a new service). Shared client libraries for calling services are fine; shared screen logic is not. BFFs are not only for mobile: a desktop web app benefits as well, since a server-side BFF can render pages, keep tokens out of the browser (the BFF holds the session and access tokens, the browser gets an HttpOnly cookie) and serve third-party integrations differently from the web. In interviews, explain the rule for the number of BFFs and where duplicated logic should go.

```python
bffs = {"ios-bff": "team-mobile", "android-bff": "team-mobile", "web-bff": "team-web"}
by_team = {}
for bff, team in bffs.items():
    by_team.setdefault(team, []).append(bff)
merge = {team: names for team, names in by_team.items() if len(names) > 1}
print("candidates to merge (same team, same experience):", merge)
# Output:
# candidates to merge (same team, same experience): {'team-mobile': ['ios-bff', 'android-bff']}
```

Create one BFF per distinct user experience and owning team, move logic duplicated across BFFs into services, and use BFFs for web as well as mobile.

![How many BFFs, reuse and desktop web](/content/15_Building_Microservices/14_User_Interfaces/diagrams/user-interfaces-13-how-many-bffs-reuse-and-desktop-web.png)

*Source: [`diagrams/user-interfaces.drawio`](/content/15_Building_Microservices/14_User_Interfaces/diagrams/user-interfaces.drawio), page 13.*

## GraphQL for user interfaces

GraphQL (topic 5) is another way to aggregate for user interfaces. Instead of a hand-written endpoint per screen, the server exposes a typed graph of data, and each client sends a query for exactly the fields its screen needs. One GraphQL server can serve many clients with different needs without new endpoints, which addresses the "different types of user interfaces" problem directly. Federation (Apollo Federation, GraphQL Mesh, WunderGraph Cosmo) lets each domain team own a subgraph that a router composes into one schema, so the graph is not owned by one central team.

GraphQL brings its own costs: query cost control (depth and complexity limits, persisted queries), caching that does not use plain HTTP caching, the N+1 problem in resolvers, and a schema that must be governed across teams. It is strongest when many clients need flexible reads over many services, and weaker for simple apps or write-heavy flows. It can be used inside a BFF, as the BFF's API to its client, or as a federated graph shared by clients. In interviews, compare GraphQL with BFFs on ownership and flexibility, not only on technology.

```python
graph = {"order": {"id": "o-9", "total": 42.0, "status": "paid", "lines": 3, "eta": "2026-12-06",
                   "invoice_url": "/invoices/o-9.pdf"}}

def resolve(query_fields):                        # each client asks for exactly what it shows
    return {f: graph["order"][f] for f in query_fields}

print("watch app:", resolve(["status"]))
print("web:", resolve(["id", "total", "status", "eta", "invoice_url"]))
# Output:
# watch app: {'status': 'paid'}
# web: {'id': 'o-9', 'total': 42.0, 'status': 'paid', 'eta': '2026-12-06', 'invoice_url': '/invoices/o-9.pdf'}
```

GraphQL lets each client ask for exactly the data it needs from one schema, and federation spreads ownership of that schema across domain teams.

![GraphQL for user interfaces](/content/15_Building_Microservices/14_User_Interfaces/diagrams/user-interfaces-14-graphql-for-user-interfaces.png)

*Source: [`diagrams/user-interfaces.drawio`](/content/15_Building_Microservices/14_User_Interfaces/diagrams/user-interfaces.drawio), page 14.*

## A hybrid approach

Real systems mix these patterns. A company might run a page-based web frontend where each section belongs to a stream-aligned team, use widgets only on the busy product page, give each mobile app team a BFF, and expose a federated GraphQL graph for internal tools and partners. The choice can differ per channel and per area, as long as each part has a clear owner.

To summarize this topic: user interfaces now span many channels; who owns the frontend matters as much as how it is built; dedicated frontend teams become bottlenecks, while stream-aligned teams need shared specialists, a design system and tooling; split the frontend by page first and by widget when several teams share a page; respect the constraints of mobile and external channels; avoid a central aggregating gateway owned by one team for all clients; prefer BFFs owned by each client team; and use GraphQL where many clients need flexible reads. In interviews, choose patterns per channel and name the owning team for each piece.

```text
channel          frontend pattern            aggregation          owner
---------------  --------------------------  -------------------  ------------------------
website          page-based micro frontends  per-section BFFs     stream-aligned teams
product page     widgets on one page         widget backends      catalog, pricing, reviews
mobile apps      one app per platform        mobile BFF           mobile team
partners, tools  -                           federated GraphQL    domain teams (subgraphs)
```

Mix frontend and aggregation patterns per channel and area, as long as each piece has a clear owning team and business logic stays in the services.

![A hybrid approach](/content/15_Building_Microservices/14_User_Interfaces/diagrams/user-interfaces-15-a-hybrid-approach.png)

*Source: [`diagrams/user-interfaces.drawio`](/content/15_Building_Microservices/14_User_Interfaces/diagrams/user-interfaces.drawio), page 15.*
