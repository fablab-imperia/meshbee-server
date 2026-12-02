# Changelog

## [2.3.0](https://github.com/fablab-imperia/meshbee-server/compare/2.2.0...2.3.0) (2026-12-02)


### Features

* **api:** serve an HTML page at the root instead of JSON ([#77](https://github.com/fablab-imperia/meshbee-server/issues/77)) ([#101](https://github.com/fablab-imperia/meshbee-server/issues/101)) ([eeb3168](https://github.com/fablab-imperia/meshbee-server/commit/eeb3168fd5c0df10e029c0fde3e22a0d2ec624aa))
* **mail:** skip emails to reserved domains and unknown TLDs ([#100](https://github.com/fablab-imperia/meshbee-server/issues/100)) ([8557164](https://github.com/fablab-imperia/meshbee-server/commit/8557164511ef2221f965a044ecba726492ba6693))


### Documentation

* **mqtt:** document the broker accounts and how to change their passwords ([#98](https://github.com/fablab-imperia/meshbee-server/issues/98)) ([82420ac](https://github.com/fablab-imperia/meshbee-server/commit/82420acfe3b9370451cf2fc7a08024f54b8933fe))

## [2.2.0](https://github.com/fablab-imperia/meshbee-server/compare/2.1.1...2.2.0) (2026-11-24)


### Features

* **admin:** view, upload and remove a hive's photo ([#3](https://github.com/fablab-imperia/meshbee-server/issues/3)) ([#94](https://github.com/fablab-imperia/meshbee-server/issues/94)) ([733e972](https://github.com/fablab-imperia/meshbee-server/commit/733e972349885d18a63f2541f190b1181e9e1f5b))
* **api:** hive photo upload, stored on a local volume ([#3](https://github.com/fablab-imperia/meshbee-server/issues/3)) ([#94](https://github.com/fablab-imperia/meshbee-server/issues/94)) ([733e972](https://github.com/fablab-imperia/meshbee-server/commit/733e972349885d18a63f2541f190b1181e9e1f5b))
* **core:** pluggable error reporting, with a Rollbar backend ([#56](https://github.com/fablab-imperia/meshbee-server/issues/56)) ([#89](https://github.com/fablab-imperia/meshbee-server/issues/89)) ([d568ea7](https://github.com/fablab-imperia/meshbee-server/commit/d568ea760824c334a849676304a944bd365ddddd))
* **mqtt:** upgrade Mosquitto to 2.1-alpine, password-file plugin, real healthcheck ([#46](https://github.com/fablab-imperia/meshbee-server/issues/46)) ([#93](https://github.com/fablab-imperia/meshbee-server/issues/93)) ([a6afb3a](https://github.com/fablab-imperia/meshbee-server/commit/a6afb3a6c9537cbd042d12fa06229124f1418655))


### Bug Fixes

* **compose:** migrate and seed run the api image instead of a stale copy of their own ([#89](https://github.com/fablab-imperia/meshbee-server/issues/89)) ([d568ea7](https://github.com/fablab-imperia/meshbee-server/commit/d568ea760824c334a849676304a944bd365ddddd))
* **just:** mqtt-passwd keeps an existing passwd unless --force ([#46](https://github.com/fablab-imperia/meshbee-server/issues/46)) ([#93](https://github.com/fablab-imperia/meshbee-server/issues/93)) ([a6afb3a](https://github.com/fablab-imperia/meshbee-server/commit/a6afb3a6c9537cbd042d12fa06229124f1418655))
* **security:** replace python-jose with PyJWT ([#92](https://github.com/fablab-imperia/meshbee-server/issues/92)) ([748c000](https://github.com/fablab-imperia/meshbee-server/commit/748c000c70a5452e7b383bc023db5a7a121dc10a))

## [2.1.1](https://github.com/fablab-imperia/meshbee-server/compare/2.1.0...2.1.1) (2026-11-24)


### Bug Fixes

* **security:** run PostgreSQL 18 on a new pgdata volume ([#34](https://github.com/fablab-imperia/meshbee-server/issues/34)) ([#87](https://github.com/fablab-imperia/meshbee-server/issues/87)) ([398641f](https://github.com/fablab-imperia/meshbee-server/commit/398641f83e81590cff9bdbf5dc0f0ab25d55da08))

## [2.1.0](https://github.com/fablab-imperia/meshbee-server/compare/2.0.0...2.1.0) (2026-11-19)


### Features

* **api:** coordinates only on apiari, drop them from arnie ([#84](https://github.com/fablab-imperia/meshbee-server/issues/84)) ([#85](https://github.com/fablab-imperia/meshbee-server/issues/85)) ([e937812](https://github.com/fablab-imperia/meshbee-server/commit/e937812439c328f1869171927f402967458e3f0a))


### Bug Fixes

* **admin:** edit forms no longer make every input read-only and required ([#85](https://github.com/fablab-imperia/meshbee-server/issues/85)) ([e937812](https://github.com/fablab-imperia/meshbee-server/commit/e937812439c328f1869171927f402967458e3f0a))
* **mqtt:** drop duplicate readings within a time window ([#4](https://github.com/fablab-imperia/meshbee-server/issues/4)) ([#82](https://github.com/fablab-imperia/meshbee-server/issues/82)) ([9b9741d](https://github.com/fablab-imperia/meshbee-server/commit/9b9741d5d85b4c3aa1f1cb579c7b7ed16f9decb9))

## [2.0.0](https://github.com/fablab-imperia/meshbee-server/compare/1.2.0...2.0.0) (2026-11-04)


### ⚠ BREAKING CHANGES

* **api:** share with unknown emails as pending invitations ([#40](https://github.com/fablab-imperia/meshbee-server/issues/40))
* **api:** hive ownership, apiaries and sharing per apiary (#2, #36) ([#39](https://github.com/fablab-imperia/meshbee-server/issues/39))
* **db:** move the schema and its logic into meshbee_core with SQLModel and Alembic ([#13](https://github.com/fablab-imperia/meshbee-server/issues/13)) (#30)

### Features

* **api:** apiary invitations and share notices by email ([#55](https://github.com/fablab-imperia/meshbee-server/issues/55)) ([8688b1d](https://github.com/fablab-imperia/meshbee-server/commit/8688b1dc6c115377a2d0222483b91d3758d57581))
* **api:** configurable outgoing email over any SMTP server ([#53](https://github.com/fablab-imperia/meshbee-server/issues/53)) ([8688b1d](https://github.com/fablab-imperia/meshbee-server/commit/8688b1dc6c115377a2d0222483b91d3758d57581))
* **api:** correct and delete readings, admin page sharing and manual readings ([#21](https://github.com/fablab-imperia/meshbee-server/issues/21), [#42](https://github.com/fablab-imperia/meshbee-server/issues/42)) ([#44](https://github.com/fablab-imperia/meshbee-server/issues/44)) ([8489b93](https://github.com/fablab-imperia/meshbee-server/commit/8489b93a811c8281735cde73234a48d72f8758ff))
* **api:** hive ownership, apiaries and sharing per apiary ([#2](https://github.com/fablab-imperia/meshbee-server/issues/2), [#36](https://github.com/fablab-imperia/meshbee-server/issues/36)) ([#39](https://github.com/fablab-imperia/meshbee-server/issues/39)) ([31d5858](https://github.com/fablab-imperia/meshbee-server/commit/31d585817005b9763fc1e3bfb996b6061f2625c3))
* **api:** lightweight admin page at /admin over the admin API ([#41](https://github.com/fablab-imperia/meshbee-server/issues/41)) ([#43](https://github.com/fablab-imperia/meshbee-server/issues/43)) ([3957568](https://github.com/fablab-imperia/meshbee-server/commit/39575688f06406b60506526dbcbdc230015a2154))
* **api:** share with unknown emails as pending invitations ([#40](https://github.com/fablab-imperia/meshbee-server/issues/40)) ([8688b1d](https://github.com/fablab-imperia/meshbee-server/commit/8688b1dc6c115377a2d0222483b91d3758d57581))
* **auth:** redeemable, revocable refresh tokens backed by token_sessione ([#16](https://github.com/fablab-imperia/meshbee-server/issues/16)) ([#60](https://github.com/fablab-imperia/meshbee-server/issues/60)) ([cda2af3](https://github.com/fablab-imperia/meshbee-server/commit/cda2af391e91c273b4f0c3c7fe277b07f6a88cd2))
* **auth:** self-service password reset by email ([#54](https://github.com/fablab-imperia/meshbee-server/issues/54)) ([8688b1d](https://github.com/fablab-imperia/meshbee-server/commit/8688b1dc6c115377a2d0222483b91d3758d57581))
* **db:** define the schema in meshbee_core and migrate it with Alembic ([8254be6](https://github.com/fablab-imperia/meshbee-server/commit/8254be6db59dc9f9d33c9275d486ff3e8d6b023e))
* **db:** move the schema and its logic into meshbee_core with SQLModel and Alembic ([#13](https://github.com/fablab-imperia/meshbee-server/issues/13)) ([#30](https://github.com/fablab-imperia/meshbee-server/issues/30)) ([213377f](https://github.com/fablab-imperia/meshbee-server/commit/213377f1c971c1407a257b0eba8cc6fb100f242d))
* **deploy:** production compose layer with Caddy HTTPS ([#52](https://github.com/fablab-imperia/meshbee-server/issues/52)) ([5145346](https://github.com/fablab-imperia/meshbee-server/commit/514534651e0cb604f27e22dc8e2e9002b0c48d23))
* Improve Admin page. Add optional paging on the API list routes ([#50](https://github.com/fablab-imperia/meshbee-server/issues/50)) ([#51](https://github.com/fablab-imperia/meshbee-server/issues/51)) ([8a1b4fc](https://github.com/fablab-imperia/meshbee-server/commit/8a1b4fc604279f1c8e6e7115b1adcb034b697484))


### Bug Fixes

* drop the unused uvicorn __main__ block, run the images as non-root, add SonarQube Cloud rating badges ([#58](https://github.com/fablab-imperia/meshbee-server/issues/58)) ([b6a9e93](https://github.com/fablab-imperia/meshbee-server/commit/b6a9e9333081459d9e8b3381a14bff80564f1f08))
* **mqtt:** store an out-of-range measurement as null instead of dropping the reading ([42eceb7](https://github.com/fablab-imperia/meshbee-server/commit/42eceb7904215f99e58aedd1943513146fa6d4f9))
* **mqtt:** store an out-of-range measurement as null instead of dropping the reading ([#48](https://github.com/fablab-imperia/meshbee-server/issues/48)) ([#49](https://github.com/fablab-imperia/meshbee-server/issues/49)) ([42eceb7](https://github.com/fablab-imperia/meshbee-server/commit/42eceb7904215f99e58aedd1943513146fa6d4f9))
