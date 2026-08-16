# Corpus hand-check sample

30 pairs drawn at random (seed 20260816) from `qa_pairs.jsonl`.
For each: is this a real question, and does the reference answer actually answer it?

## 1. [#7282](https://github.com/caddyserver/caddy/issues/7282) — Persistent Caddyfile parsing issue - "Error: adapting config using caddyfile..."

*2025-10-01 · answered by mohammed90 · closed as not_planned*

**Question**

> ### Issue Details
> 
> Actual error message
> `Error: adapting config using caddyfile: parsing caddyfile tokens for 'storage': wrong argument count or unexpected line ending after`
> 
> Backstory
> 
> I've been trying to get caddy to work with s3 storage for a few days now. Any time I bring in an s3 storage module and set it up with basic/minimal config, I get the error mentioned above.
> 
> I thought it might be an obscure issue with the s3 modules I was using, so I tried rolling my own updated minimalistic one [here](github.com/owens3364/caddy-s3). I even thought that it might be an issue parsing modules with numbers in their name, so tried renaming 's3' to 'sthree', but that didn't work either.
> 
> My Caddyfile is this
> 
> ```plaintext
> {
> 	admin off
> 	email {$GHES_SUPPORT_EMAIL}
> 	order coraza_waf first
> 	order cache before rewrite
> 	log {
> 		output file /var/log/caddy/coraza.log
> 		format json
> 		level info
> 		include "http.handlers.waf"
> 	}
> 	storage sthree {
> 		bucket {$S3_BUCKET_NAME}
> 		region {$S3_BUCKET_REGION}
> 	}
> }
> 
> (waf) {
> 	coraza_waf {
> 		load_owasp_crs
> 		directives `
> 		Include @coraza.conf-recommended
> 		Include @crs-setup.conf.example
> 		Include @owasp_crs/*.conf
> 		SecDefaultAction "phase:3,log,auditlog,pass"
> 		SecDefaultAction "phase:4,log,auditlog,pass"
> 		SecDefaultAction "phase:5,log,auditlog,pass"
> 		SecRuleEngine On
> 		SecAuditEngine On
> 		SecAuditLogParts ABIJDEFHZ
> 		SecAuditLog /var/log/caddy/modsec_audit.log
> 		SecAuditLogFormat json
> 		SecResponseBodyAccess On
> 		SecRequestBodyLimit 52428800
> 		SecRequestBodyNoFilesLimit 1048576
> 		SecRequestBodyInMemoryLimit 1048576
> 		SecRule REQUEST_COOKIES:_fi_sess ".*" "id:100001,phase:1,pass,nolog,ctl:ruleRemoveTargetById=942100;REQUEST_COOKIES:_fi_sess"
> 		SecRule GEO:COUNTRY_CODE "!@eq US" "id:100002,phase:1,deny,status:403,log,auditlog,msg:'Non-US Blocked'"
> 		SecRule REQUEST_URI "@beginsWith /git-upload-pack" "phase:2,nolog,pass,ctl:requestBodyLimit=262144000"
> 		`
> 	}
> 
> 	handle_errors 403 {
> 		header X-Blocked "true"
> 		respond "Your request was blocked. Request ID: {http.request.uuid}"
> 	}
> }
> {$GHES_DOMAIN}, *.{$GHES_DOMAIN} {
> 	rate_limit {
> 		zone individual {
> 			key {remote_host}
> 			window 10s
> 			events 5000
> 		}
> 		zone overall {
> 			key static
> 			window 1m
> 			events 30000
> 		}
> 	}
> 	import waf
> 	tls {
> 		dns route53 {
> 			region {$GHES_DOMAIN_REGION}
> 		}
> 	}
> 	reverse_proxy {$GHES_PRIVATE_URL} {
> 		transport http {
> 			tls_insecure_skip_verify
> 		}
> 		header_up X-Forwarded-Proto https
> 	}
> 	handle {
> 		@assets host {$GHES_CACHEABLE_SUBDOMAIN}.{$GHES_DOMAIN}
> 		reverse_proxy {$GHES_PRIVATE_URL} {
> 			transport http {
> 				tls_insecure_skip_verify
> 			}
> 			header_up X-Forwarded-Proto https
> 		}
> 		cache {
> 			allowed_http_verbs GET
> 			otter
> 			ttl 24h
> 			timeout {
> 				backend 10s
> 				cache 10ms
> 			}
> 		}
> 	}
> 	header {
> 		Strict-Transport-Security "max-age=31536000; includeSubDomains; preload"
> 		X-Content-Type-Options "nosniff"
> 		X-Frame-Options "DENY"
> 		Referrer-Policy "no-referrer"
> 	}
> }
> ```
> And my caddy build command with xcaddy is this
> ```bash
> GOOS=linux GOARCH=arm64 ~/go/bin/xcaddy build \
>   --with github.com/corazawaf/coraza-caddy/v2 \
>   --with github.com/caddy-dns/route53@v1.6.0-beta.1 \
>   --with github.com/caddyserver/cache-handler \
>   --with github.com/darkweak/storages/otter/caddy \
>   --with github.com/mholt/caddy-ratelimit \
>   --with github.com/owens3364/caddy-s3@cbaf3df
> ```
> I get that error if I hardcode environment variables, remove args, or try all kinds of 'storage sthree' variations.
> 
> At this point it's either an issue with caddy or something very subtle that I missed.
> 
> Please advise.
> 
> ### Assistance Disclosure
> 
> _No response_
> 
> ### If AI was used, describe the extent to which it was used.
> 
> _No response_

**Reference answer**

> You're definitely not running the caddy binary you think you're running. How are you running caddy? What's the exact command? Xcaddy builds the executable and keeps it in the current directory. Maybe it's running `caddy` that's in `PATH` which may not have the plugin.
> 
> Since this issue tracker is reserved for actionable development items, I'm going to close this, but we have a [community forum](https://caddy.community) where more people will be exposed to your question, including people who may be more expert or experienced with the specific question you're facing. I hope you'll ask your question there, and thanks for understanding!

---

## 2. [#6482](https://github.com/caddyserver/caddy/issues/6482) — no certificate available for <docker container ip>

*2024-07-27 · answered by mohammed90 · closed as not_planned*

**Question**

> Hi dear caddy Team, 
> I got a problem today that I am not able to fix by myself.
> 
> Somehow I get the error: 
> ```
> caddy-1  | {"level":"debug","ts":1722078527.5707881,"logger":"http.stdlib","msg":"http: TLS handshake error from 167.235.203.100:35474: no certificate available for '172.19.0.2'"}
> ```
> 
> `172.19.0.2` is the docker container's IP but I setup a proper IP in my Caddyfile which is the `<public ip>`.
> 
> Did I misused caddy here? How can I tell it, just to use self-signed certs and to use my public ip?
> 
> `docker-compose.yml`:
> 
> ```
> services:
>   caddy:
>     image: caddy
>     restart: unless-stopped
>     ports:
>       - "9080:9080"
>       - "9081:9081"
>     volumes:
>       - ./Caddyfile:/etc/caddy/Caddyfile
>       - caddy_data:/data
>       - caddy_config:/config
> ...
> ```
> 
> `Caddyfile`:
> 
> ```
> <public ip>:9080 {
>     reverse_proxy cadvisor:8080
>     tls internal
>     basic_auth {
>         a b
>     }
> }
> 
> <public ip>:9081 {
>     reverse_proxy node_exporter:9100
>     tls internal
>     basic_auth {
>         a b 
>     }
> }
> ```

**Reference answer**

> Pretty sure this is due to Docker's userspace proxying, where Docker acts as a reverse-proxy replacing the Host header. I'm not sure what's the best way to resolve this without using `host` network mode. I forget the certificate selection logic in the case of IP addresses. It's special handling because IP addresses do not come in the SNI.
> 
> This is more of a usage question of how to configure Caddy and Docker to work in a specific situation. It's best if you ask the question in the forum (https://caddy.community/) for more eyes and other Caddy/Docker experts to see and help you. We reserve the issue tracker for bugs, so I'll close this.

---

## 3. [#5601](https://github.com/caddyserver/caddy/issues/5601) — use browse flag when folder has index.html

*2023-06-28 · answered by mohammed90 · closed as not_planned*

**Question**

> use browse flag when folder has index.html
> 
> ```shell
> $ tree            
> .
> ├── Caddyfile
> ├── Caddyfile-browse
> ├── README.md
> └── index.html
> 
> 0 directories, 4 files
> ```
> 
> ```shell
> addy run --config ./Caddyfile-browse
> ```
> 
> but 
> ![image](https://github.com/caddyserver/caddy/assets/77253497/3a744fc8-2858-44ae-b665-f6d4203339d6)

**Reference answer**

> Thanks for your question, and we're thrilled that you're using Caddy! This looks more like a question about how to use Caddy rather than a bug report or feature request. Since this issue tracker is reserved for actionable development items, I'm going to close this, but we have a [community forum](https://caddy.community) where more people will be exposed to your question. Please don't forget to fill out the help template in full. I hope you'll ask your question there, and thanks for understanding!

---

## 4. [#6474](https://github.com/caddyserver/caddy/issues/6474) — What is the Caddy equivalent of Nginx upstream directive?

*2024-07-25 · answered by mholt · closed as completed*

**Question**

> In Nginx, we write:
> ```
> upstream backend {
>     server backend1.example.com;
>     server backend2.example.com;
>     server backend3.example.com;
> }
> 
> location = /vis {
>     auth_request http://authserver:2077/api/auth/check_user;
>     proxy_pass http://backend/vis/index.html;
> }
> location /vis {
>     proxy_pass http://backend;
> }
> ```
> 
> The advantage of defining an upstream group is to avoid repeating the server definitions when the upstream is used multiple times.
> 
> Here's the Caddyfile where I encountered this problem: 
> 
> ```
> :3080 {
>     handle_path /vis {
>         rewrite * /vis/index.html
>         forward_auth http://authserver:2077 {
>             uri /api/auth/check_user?redirect=1
>         }
>         reverse_proxy http://172.22.164.127:18000 http://172.22.164.130:18000 {
>             header_up Host {upstream_hostport}
>         }
>     }
>     reverse_proxy /vis/* http://172.22.164.127:18000 http://172.22.164.130:18000 {
>         header_up Host {upstream_hostport}
>     }
> }
> ```
> 
> You can see that the upstream group `http://172.22.164.127:18000 http://172.22.164.130:18000` is written twice because `/vis` needs forward authentication and rewriting, while `/vis/*` does not. Therefore, I have to write two blocks to separate the logic.
> 
> This is merely an example to illustrate a potential situation where multiple upstreams may need to be used as a group multiple times. As a newcomer to Caddy, there may be other solutions that allow the reverse_proxy to be written only once. However, I believe there must be cases where the same upstream needs to be referenced multiple times. Even if there is only one upstream server, giving it a name to refer to is better for readability and maintainability.

**Reference answer**

> We use canned responses instead of issue templates. One of them does point users to the forum, and sometimes we'll tell them later. It's better if we triage issues instead of leaving users to choose for themselves what is to be done. For example I wasn't sure at first if this issue was a feature request or a question to answer.

---

## 5. [#5279](https://github.com/caddyserver/caddy/issues/5279) — handel https in custome domain ssl

*2023-01-02 · answered by mholt · closed as completed*

**Question**

> hi
> I have a saas system in which the user can define other domains. And by setting the saas server ip on any domain with ssl, it can see saas.
> After much research, I came to the conclusion that caddy can solve this problem . do this package can solve my problem??****
> 
> (main domain)
> sitename.com
> customer can create self subdomain like  my.sitename.com . maybe add to self domain like my.example.com 
> 
> **i want to handel ssl in my.example.com**

**Reference answer**

> You're looking for this article on our wiki: https://caddy.community/t/serving-tens-of-thousands-of-domains-over-https-with-caddy/11179?u=matt
> 
> Since this issue tracker is reserved for actionable development items, I'm going to close this, but we have a [community forum at caddy.community](https://caddy.community) that hosts our wiki where you can post further questions. Thanks!

---

## 6. [#3352](https://github.com/caddyserver/caddy/issues/3352) — Is it possible to add caddy_2.0.0_linux_armv5.tar.gz?

*2020-05-05 · answered by francislavoie · closed as completed*

**Question**

> Hello,
> 
> I notice that there is no `caddy_2.0.0_linux_armv5.tar.gz` in official distributions. Is it possible to add `caddy_2.0.0_linux_armv5.tar.gz` to official distributions?
> 
> Thanks a lot.

**Reference answer**

> I'm not sure it's likely we'll add support for older architectures than we already have. You can build it from source quite easily yourself though, just follow the instructions in the README!
> 
> You might run into some issues on armv5, see https://github.com/golang/go/wiki/GoArm#lack-of-floating-point-hardware-on-armv5 but you might also not have any problems!

---

## 7. [#5763](https://github.com/caddyserver/caddy/issues/5763) — about certificates  Auto Renew on "2096:443"

*2023-08-18 · answered by mohammed90 · closed as not_planned*

**Question**

> My vps‘s https 443 requests are fallback by a frontservice to port 2096，which is bind by caddy
> 
> ```
>     caddy:
>         image: caddy:latest
>         container_name: caddy
>         restart: unless-stopped
>         logging:
>             options:
>                 max-size: 10m
>         ports:
>             - "80:80"
>             - "2096:443"
>             - "2096:443/udp"
>         volumes:
>             - ./caddy/Caddyfile:/etc/caddy/Caddyfile
>             - caddy_data:/data
>             - caddy_config:/config
>             -
>     volumes:
>         caddy_data:
>             external: true
>         caddy_config:
>             external: true
> ```
> 
> my caddy  server hold a revese proxy to a container service：
> here is the Caddyfile:
> ```
> xxx.mydomain.com:2096 {
>     handle {
>         reverse_proxy container_name1:80
>     }
>     encode gzip
>     log {
>         format console
>     }
> }
> ```
> 
> my question is，if  i change the config to this： close port 80
> 
>         ports:
>            # - "80:80" close 80 port bind
>             - "2096:443"
>             - "2096:443/udp"
> 
> 90days later ，Will the certificates  Auto Renew Successfully？

**Reference answer**

> Thanks for your question, and we're thrilled that you're using Caddy! This looks more like a question about how to use Caddy rather than a bug report or feature request. Since this issue tracker is reserved for actionable development items, I'm going to close this, but we have a [community forum](https://caddy.community) where more people will be exposed to your question, including people who may be more expert or experienced with the specific question you're facing. I hope you'll ask your question there, and thanks for understanding!

---

## 8. [#5991](https://github.com/caddyserver/caddy/issues/5991) — wildcard prefix to virtual host

*2023-12-17 · answered by francislavoie · closed as not_planned*

**Question**

> Hello,
> 
> I'm migrating some of services from apache to caddy and was looking for a wildcard domain with a prefix like:
> 
> ```
> new-*.yyy.zzz:443 {
>      import common
>      root /some/where/there
> }
> 
> old-*:80 {
>      import common
>      root /some/where/here
> }
> ```
> 
> I tried it on the latest version and found that caddy does not support it.
> 
> Thanks

**Reference answer**

> The difference is that Caddy uses the site address for determining the name to use for certificate issuance. If you don't use a name that's compatible with PKI/DNS infrastructure, then it can't do its job.
> 
> If all you need is to match hostnames with a pattern, then write your config like this https://caddyserver.com/docs/caddyfile/patterns#wildcard-certificates and use a `header_regexp Host` matcher (instead of the `host` matcher which enforces these rules).

Cited docs: <https://caddyserver.com/docs/caddyfile/patterns#wildcard-certificates>

---

## 9. [#4375](https://github.com/caddyserver/caddy/issues/4375) — Prevent Caddy from adding any headers with reverse_proxy

*2021-10-08 · answered by francislavoie · closed as completed*

**Question**

> Good Morning
> 
> I want to prevent Caddy from adding any headers when using reverse_proxy (specifically X-Forwarded-For). The reason why I want to do this is because I need to use a setup where I have two reverse proxies, and I want to keep the X-Forwarded-For header given by the first proxy without having the second proxy append any value. Security is not an issue as the second proxy only accepts requests from the first one, this is enforced by firewall rules.

**Reference answer**

> @ledlamp that actually doesn't work, because by that point, the request header will already have been temporarily transformed by `reverse_proxy`, so that becomes a no-op (also FYI that placeholder can be shortened to `{header.X-Forwarded-For}`, see https://caddyserver.com/docs/caddyfile/concepts#placeholders)
> 
> I did a bit of experimenting, and this works:
> 
> ```
> @extractXFF header_regexp XFF X-Forwarded-For (.*)
> route @extractXFF
> 
> reverse_proxy localhost:8882 {
> 	header_up X-Forwarded-For {re.XFF.1}
> }
> ```
> 
> To explain, here we're using a `header_regexp` matcher to extract the value from the incoming `X-Forwarded-For` header, and the capture group result gets stored in the placeholder replacer. We're using a dummy `route` here because matchers need a handler attached to them for them to run, so we can just use `route` as a no-op handler. Then, in `reverse_proxy`, the value from the regexp capture is used to overwrite the value of the header after `reverse_proxy` modified it.
> 
> Still though, I don't think this is a good idea. I think it's a "bug" in your backend if you need this, since Caddy is "convention compliant" here, augmenting the header with the remote IP it sees. I strongly suggest looking into addressing that in your upstream app first, before going this route.

Cited docs: <https://caddyserver.com/docs/caddyfile/concepts#placeholders>

---

## 10. [#5653](https://github.com/caddyserver/caddy/issues/5653) — caddy_build_info metric

*2023-07-25 · answered by mholt · closed as completed*

**Question**

> At some point, I'd compiled `caddy` with:
> 
> ```
> xcaddy build master --with github.com/corazawaf/coraza-caddy/v2
> ```
> 
> Weeks later, I wanted to verify which commit had been deployed, however I discovered that `go_build_info` only lists `version="(devel)"` (though this info is also available in `caddy version`).
> 
> `caddy_build_info` should be added which mimics what `prometheus_build_info` does: https://github.com/prometheus/prometheus/blob/657da2eb98451210ef81b9b1dbe377fc725cc994/web/api/v1/api.go#L126-L134

**Reference answer**

> The commit is in the output of `caddy version` as you mention:
> 
> ```
> $ xcaddy build master --with github.com/corazawaf/coraza-caddy/v2
> ...
> 
> $ ./caddy version
> v2.7.0-beta.2.0.20230725154156-18c309b5fa18 h1:QeEaO1pPKiBxP38PnLuBLjTj6QTYQlBXf7iK4iWXHTA=
> ```
> 
> In this case, as per Go module conventions, the nearest tag is `v2.7.0-beta.2` and the commit is `18c309b5fa18`.
> 
> You can also get this information from `./caddy build-info`:
> 
> ```
> ...
> dep	github.com/caddyserver/caddy/v2	v2.7.0-beta.2.0.20230725154156-18c309b5fa18 h1:QeEaO1pPKiBxP38PnLuBLjTj6QTYQlBXf7iK4iWXHTA=
> ...
> ```

---

## 11. [#6552](https://github.com/caddyserver/caddy/issues/6552) — automatic_https `"disable"` is an unknown field

*2024-08-29 · answered by mohammed90 · closed as not_planned*

**Question**

> I am using the `caddy:2.8.4` docker image and I have a JSON file as configuration:
> 
> ```json
> {
>     "apps": {
>         "http": {
>             "http_port": 5000,
>             "servers": {
>                 "automatic_https": {
>                     "disable": true
>                 },
> ...
> ```
> 
> I start Caddy using the command:
> 
> ```shell
> caddy run --config /config/config.json
> ```
> 
> (Actually this is specified in a docker compose file as a `"command"` value:)
> ```
>     command: [
>       "caddy",
>       "run",
>       "--config",
>       "{{website_webserver_service_config_docker_mount_point}}/config.json"
>     ]
> ```
> 
> It does find that config file, all fine, but when starting it tells me:
> 
> ```
> website  | Error: loading initial config: loading new config: loading http app module: decoding module config: http: json: unknown field "disable"
> ```
> 
> Which is strange, since it is mentioned in the docs:
> 
> <https://caddyserver.com/docs/json/apps/http/servers/automatic_https/>:
>  
> ![image](https://github.com/user-attachments/assets/55ce4c04-d130-4a1c-87a1-fc3ac20aad39)
> 
> Is this a bug? Or is the `"disable'` key too new for my Caddy image/version?
> 
> Background: I am already doing TLS and TLS termination in front of Caddy using a Traefik reverse proxy. I don't need or want Caddy doing any HTTPS stuff, unless necessary, which I currently think it is not for my setup.

**Reference answer**

> You don't have proper nesting of the config. The `servers` field consists of an string/server-config map, where you can assign names to server config. It's more clear when you check the config structure at the `servers` level [here](https://caddyserver.com/docs/json/apps/http/servers/). You need to do something like:
> 
> ```json
> {
>     "apps": {
>         "http": {
>             "http_port": 5000,
>             "servers": {
>                     "srv0": {
>                         "automatic_https": {
>                             "disable": true
>                         },
> ...
> ```
> 
> Since this issue tracker is reserved for actionable development items, I'm going to close this, but we have a [community forum](https://caddy.community) where more people will be exposed to your question, including people who may be more expert or experienced with the specific question you're facing. I hope you'll ask your future question there, and thanks for understanding!

Cited docs: <https://caddyserver.com/docs/json/apps/http/servers/>

---

## 12. [#5479](https://github.com/caddyserver/caddy/issues/5479) — Invalid Certificate SAN (Subject Alternative Name) when trying to use internal local CA with External IP Addresses

*2023-04-04 · answered by francislavoie · closed as not_planned*

**Question**

> Hello I am having an Issue with the Internal certificate generation for IP Addresses
> I am using the latest caddy version v2.6.4 with no additional modules
> All the logs down below is truncated and the IPs and Domains was replace with dummy values
> The Server Internal IP is 10.0.0.128
> The External IP I will mark as x.x.x.x
> The Remote Machine IP is y.y.y.y
> And Domain name replaced with my-domain.org
> 
> the simplest configuration that produce the error I am encountering is 
> ```
> {
>         debug
> }
> 
> :443 {
>         tls internal {
>                 on_demand
>         }
>         respond "Hello HTTPS \"{http.request.uuid}\" from {remote}" 203
> }
> 
> :80 {
>         respond "Hello \"{http.request.uuid}\" from {remote}" 203
> }
> ```
> 
> In short I am trying to use the local internal CA to generate certificates for the main domain and any external IP as well
> Not that this CA certificate is generated by caddy at the start and is trusted by the system and also I installed it on my local machine it's called root.crt
> 
> 
> when I call `curl -v  https://x.x.x.x --cacert root.crt` from my local machine ( or other remote machine via SSH ) I get this response 
> > curl: (60) SSL: no alternative certificate subject name matches target host name 'x.x.x.x'
> 
> And Caddy Logs :
> ```
> {"logger":"tls.handshake","msg":"no matching certificates and no custom selection logic","identifier":"10.0.0.128"}
> {"logger":"tls.handshake","msg":"all external certificate managers yielded no certificates and no errors","remote_ip":"y.y.y.y","remote_port":"51584","sni":""}
> {"logger":"tls","msg":"stapling OCSP","error":"no OCSP stapling for [10.0.0.128]: no OCSP server specified in certificate","identifiers":["10.0.0.128"]}
> {"logger":"tls.cache","msg":"added certificate to cache","subjects":["10.0.0.128"],"expiration":1680623841,"managed":true,"issuer_key":"local","hash":"zhashz","cache_size":1,"cache_capacity":10000}
> {"logger":"events","msg":"event","name":"cached_managed_cert","id":"ba9d93bb-e983-4fc0-91ee-a82bbc1dea06","origin":"tls","data":{"sans":["10.0.0.128"]}}
> {"logger":"tls.handshake","msg":"loaded certificate from storage","remote_ip":"y.y.y.y","remote_port":"51584","subjects":["10.0.0.128"],"managed":true,"expiration":1680623841,"hash":"zhashz"}
> 
> {"logger":"tls.handshake","msg":"choosing certificate","identifier":"10.0.0.128","num_choices":1}
> {"logger":"tls.handshake","msg":"default certificate selection results","identifier":"10.0.0.128","subjects":["10.0.0.128"],"managed":true,"issuer_key":"local","hash":"zhashz"}
> {"logger":"tls.handshake","msg":"matched certificate in cache","remote_ip":"y.y.y.y","remote_port":"58764","subjects":["10.0.0.128"],"managed":true,"expiration":1680623841,"hash":"zhashz"}
> 
> ```
> 
> Note that the identifier and SAN (Subject Alternative Name) is the Internal IP (10.0.0.128) of the server not the External(x.x.x.x)
> And the Error with the TLS Handshake is that the target host name is x.x.x.x does not match the target on the certificate
> caddy succeed in issuing the certificate but to the wrong IP. so the TLS fails and curl can't get a valid responde and I can't open the IP in my browser, I get ERR_CERT_COMMON_NAME_INVALID
> 
> when I call `curl -v  https://my-domain.org' --cacert root.crt`
> I get a successful response from every machine I use and I can omit `--cacert root.crt` flag as long as I installed the root CA in the machine
> Also Caddy Logs:
> ```
> {"logger":"tls.handshake","msg":"no matching certificates and no custom selection logic","identifier":"my-domian.org"}
> {"logger":"tls.handshake","msg":"all external certificate managers yielded no certificates and no errors","remote_ip":"y.y.y.y","remote_port":"47028","sni":"my-domian.org"}
> {"logger":"tls","msg":"stapling OCSP","error":"no OCSP stapling for [my-domian.org]: no OCSP server specified in certificate","identifiers":["my-domian.org"]}
> {"logger":"tls.cache","msg":"added certificate to cache","subjects":["my-domian.org"],"expiration":1680623296,"managed":true,"issuer_key":"local","hash":"zhashz","cache_size":2,"cache_capacity":10000}
> {"logger":"events","msg":"event","name":"cached_managed_cert","id":"850c0240-8874-42f5-9e76-de755a407cc7","origin":"tls","data":{"sans":["my-domian.org"]}}
> {"logger":"tls.handshake","msg":"loaded certificate from storage","remote_ip":"y.y.y.y","remote_port":"47028","subjects":["my-domian.org"],"managed":true,"expiration":1680623296,"hash":"zhashz"}
> 
> {"logger":"tls.handshake","msg":"choosing certificate","identifier":"my-domian.org","num_choices":1}
> {"logger":"tls.handshake","msg":"default certificate selection results","identifier":"my-domian.org","subjects":["my-domian.org"],"managed":true,"issuer_key":"local","hash":"zhashz"}
> {"logger":"tls.handshake","msg":"matched certificate in cache","remote_ip":"y.y.y.y","remote_port":"35686","subjects":["my-domian.org"],"managed":true,"expiration":1680623296,"hash":"zhashz"}
> ```
> 
> in this case the identifier and SAN (Subject Alternative Name) is the domain name and caddy successfully issued a valid certificate and the host accpepted it.
> I can even open the domain is browser and I won't get a TLS Warning.
> 
> So how can I tell caddy to issue the IP Certificate with External IP of my Server ?
> 
> also one Additional test I made is to call curl from the server itself.
> when I call `curl -v  https://x.x.x.x' from the same server 
> I get a successful response 
> 
> and Caddy logs:
> ```
> {"logger":"tls.handshake","msg":"no matching certificates and no custom selection logic","identifier":"x.x.x.x"}
> {"logger":"tls.handshake","msg":"all external certificate managers yielded no certificates and no errors","remote_ip":"x.x.x.x","remote_port":"34742","sni":""}
> {"logger":"tls","msg":"stapling OCSP","error":"no OCSP stapling for [x.x.x.x]: no OCSP server specified in certificate","identifiers":["x.x.x.x"]}
> {"logger":"tls.cache","msg":"added certificate to cache","subjects":["x.x.x.x"],"expiration":1680622859,"managed":true,"issuer_key":"local","hash":"zhashz","cache_size":3,"cache_capacity":10000}
> {"logger":"events","msg":"event","name":"cached_managed_cert","id":"c16e38f7-2d31-4baf-8100-bf30dcd55020","origin":"tls","data":{"sans":["x.x.x.x"]}}
> {"logger":"tls.handshake","msg":"loaded certificate from storage","remote_ip":"x.x.x.x","remote_port":"34742","subjects":["x.x.x.x"],"managed":true,"expiration":1680622859,"hash":"zhashz"}
> 
> {"logger":"tls.handshake","msg":"choosing certificate","identifier":"x.x.x.x","num_choices":1}
> {"logger":"tls.handshake","msg":"default certificate selection results","identifier":"x.x.x.x","subjects":["x.x.x.x"],"managed":true,"issuer_key":"local","hash":"zhashz"}
> {"logger":"tls.handshake","msg":"matched certificate in cache","remote_ip":"x.x.x.x","remote_port":"34746","subjects":["x.x.x.x"],"managed":true,"expiration":1680622859,"hash":"zhashz"}
> ```
> 
> this is weird behavior, in this case it used the identifier and SAN of the external IP correctly and the issued certificate is valid

**Reference answer**

> The problem is that clients don't send IP addresses in SNI, because the SNI spec explicitly states literal IP addresses cannot be used in SNI. See https://www.rfc-editor.org/rfc/rfc4366#section-3.1
> 
> 
> This means that the only thing Caddy can do is guess the name to use, and that guess may be wrong. So for those specific IP addresses, you won't be able to use `on_demand` to manage them, because that's how on-demand works, it looks at the name in SNI.
> 
> You'll need to have Caddy issue certs for that hostname up-front, by making a site block with that IP address (and without `on_demand`). Or you could use the `default_sni` global option, which would let you override Caddy's "guess".

---

## 13. [#6467](https://github.com/caddyserver/caddy/issues/6467) — Caddy's self-signed certificates require daily validation

*2024-07-22 · answered by francislavoie · closed as not_planned*

**Question**

> Hello, I am having a big problem with Caddy's self-signed certificates locally with LAN IP addresses.  The certificates install correctly with the following instructions, but every time I restart the computer I have to re-validate all the self-signed service certificates on each browser!
> 
> ```
>  192.168.0.100:9000 {
>    reverse_proxy 192.168.0.100:7004
>  }
> ```
> 
>  It looks like Caddy is constantly changing self-signed certificates, requiring new manual validations every time the client computer restarts.  While other applications (syncthing, cockpit, etc.) which have a self-signed SSL certificate by default require a single validation of the certificate on browsers.
> 
>  How to solve this problem ?

**Reference answer**

> Web PKI uses a chain of trust. The root cert signs the intermediate, the intermediate signs leaf certs. This is how all websites are set up. The root cert has long lifetime but is kept super-protected, and intermediates has a shorter lifetime and produces leaf certs. The leaf certs contain the actual public key matching the private key used to encrypt traffic for connections to that domain.
> 
> So what you need to do is install the _root CA cert_ on your system's trust store. Doing that, clients will trust any connection to Caddy, since Caddy will send along both the intermediate and leaf in the handshake, and the client can verify that the root cert in its trust store did indeed sign the intermediate, and by proxy the leaf was signed by that intermediate, so trusting the root means leaf certs are trusted.
> 
> In the "real world", Let's Encrypt's root CA cert is already in your system's trust store (via OS or browser automatic updates), so any connection you make to a server which had a cert issued by Let's Encrypt will be trusted because that server will have served its intermediate + leaf, and you already have the root on your system, so the chain of trust (root -> inter -> leaf) can be followed and verified.
> 
> Since you're in Docker, yes your certs are stored in `/data`. The `.key` files _must never leave that location_, that's the important part. The `.crt` files contain public information and can be pulled out. The `root.crt` is what you want to install.
> 
> We have instructions here for setting up trust when using Docker: https://caddyserver.com/docs/running#local-https-with-docker

Cited docs: <https://caddyserver.com/docs/running#local-https-with-docker>

---

## 14. [#5988](https://github.com/caddyserver/caddy/issues/5988) — systemd service changes conf file from .json to caddyfile

*2023-12-16 · answered by francislavoie · closed as not_planned*

**Question**

> I've had this happen twice now, so I thought I'd see if anyone is familiar with the issue and has a quick fix.
> 
> I was wondering why my certs weren't updating (I kept getting expiration notices and was sure I'd read that caddy renews certs with plenty of time to spare) and eventually tracked it down to my `/lib/systemd/system/caddy.service` file where I define the source of the config file.  I have changed it from Caddyfile to caddy.json in the same folder.
> ```
> [Unit]
> Description=Caddy
> Documentation=https://caddyserver.com/docs/
> After=network.target network-online.target
> Requires=network-online.target
> 
> [Service]
> Type=notify
> User=caddy
> Group=caddy
> ExecStart=/usr/bin/caddy run --environ --config /etc/caddy/caddy.json
> ExecReload=/usr/bin/caddy reload --config /etc/caddy/caddy.json --force
> TimeoutStopSec=5s
> LimitNOFILE=1048576
> LimitNPROC=512
> PrivateTmp=true
> ProtectSystem=full
> AmbientCapabilities=CAP_NET_ADMIN CAP_NET_BIND_SERVICE
> 
> [Install]
> WantedBy=multi-user.target
> ```
> 
> Both times, the ExecStart and ExecReload lines revert to referring to the Caddyfile instead of the json file.
> 
> Maybe after a caddy version update it reverts? Haven't caught it a third time, so not sure when it changes.

**Reference answer**

> Yes, it's normal. You should not edit the systemd service file installed by your package manager directly, you should set an override. See https://caddyserver.com/docs/running#overrides.
> 
> If you plan on using the admin API for making config changes, you should switch to the `caddy-api.service` file instead https://caddyserver.com/docs/running#unit-files

Cited docs: <https://caddyserver.com/docs/running#overrides.>, <https://caddyserver.com/docs/running#unit-files>

---

## 15. [#4612](https://github.com/caddyserver/caddy/issues/4612) — Despite auto_https is set to off Caddy seems to handle /.well-known/acme-challenge in a special way

*2022-03-04 · answered by mholt · closed as completed*

**Question**

> Despite auto_https is set to off Caddy seems to handle /.well-known/acme-challenge in a special way:
> ```
> $ ./caddy version
> v2.4.6 h1:HGkGICFGvyrodcqOOclHKfvJC0qTU7vny/7FhYp9hNw=
> ```
> ```
> $ cat Caddyfile 
> {
> 	auto_https off
> }
> 
> example.com:4433
> 
> tls crt.pem key.pem
> 
> respond "Hello World!"
> ```
> ```
> $ ./caddy run
> 2022/03/04 18:22:38.632	INFO	using adjacent Caddyfile
> 2022/03/04 18:22:38.635	INFO	admin	admin endpoint started	{"address": "tcp/localhost:2019", "enforce_origin": false, "origins": ["localhost:2019", "[::1]:2019", "127.0.0.1:2019"]}
> 2022/03/04 18:22:38.636	INFO	tls.cache.maintenance	started background certificate maintenance	{"cache": "0xc000226230"}
> 2022/03/04 18:22:38.637	WARN	tls	stapling OCSP	{"error": "no OCSP stapling for [example.com]: no OCSP server specified in certificate"}
> [...]
> 2022/03/04 18:25:30.152	ERROR	tls.issuance.acme	looking up info for HTTP challenge	{"host": "example.com", "error": "no information found to solve challenge for identifier: example.com"}
> 2022/03/04 18:25:30.152	ERROR	tls.issuance.acme	looking up info for HTTP challenge	{"host": "example.com", "error": "no information found to solve challenge for identifier: example.com"}
> ```
> The request and response:
> ```
> GET /.well-known/acme-challenge/test HTTP/1.1
> Host: example.com
> 
> HTTP/1.1 200 OK
> Server: Caddy
> Date: Fri, 04 Mar 2022 18:25:30 GMT
> Content-Length: 12
> 
> Hello World!
> ```
> ```

**Reference answer**

> I think things are working as expected. Even if Caddy isn't supposed to manage certificates for the sites defined in its config (that's what `auto_https` off means), it needs to be able to solve ACME challenges as part of a cluster.
> 
> If the log messages are what you're concerned about, you can disregard them in this case. They're harmless, just informational. (But we don't know whether it's an actual _error_ or just informational/debugging, so we print them at error level to be safe. Only the user can determine whether attention is actually warranted.)

---

## 16. [#3721](https://github.com/caddyserver/caddy/issues/3721) — hi guys, caddy looks and sounds good BUT how do we make it really dummy for everyone to have http3 + automatic letsencrypt for ALL domain names?

*2020-09-13 · answered by mohammed90 · closed as completed*

**Question**

> Look at this code, it's fasthttp and automagically u get https 
> https://play.golang.org/p/GPzMpGZIeLN
> 
> i'm not saying from a code's point of view but even the coding is easy to understand and deploy.
> 
> I've read through A LOT about Caddy's documentation and https and this and that CaddyFile setting etc... and there's no no-brainer guide on how to use Caddy with http3 and all domain names enabled with letsencrypt.
> 
> come on. seriously... if the --enable-quic is obsolete etc, can please not put in to confuse the setting up? what's the latest that is usable? coz there seems like 3 versions of how to set up caddy on 3 different versions of caddy etc.
> 
> I prefer CaddyFile please, the latest. please help coz i've never read through any documentation that is so frustrating for something that should be so simple and straight forward.
> 
> 1. http3 
> 2. letsencrypt
> 3. all domain names automatic https
> 
> is that a lot to ask for? i can do the reverse proxy thereafter... hopefully.
> p.s. : truly sorry coz it's first time i've tried so many styles on something like this. i think maybe u guys can consider doing some documentation of versioning. e.g. caddy 2.0 doc or something.

**Reference answer**

> Thanks for your question, and we're thrilled that you're using Caddy! This looks more like a question about how to use Caddy rather than a bug report or feature request. Since this issue tracker is reserved for actionable development items, I'm going to close this, but we have a [community forum](https://caddy.community) where more people will be exposed to your question, including people who may be more expert or experienced with the specific question you're facing. I hope you'll ask your questions there, and thanks for understanding!
> 
> You're just looking for the global option `experimental_http3`, as [documented here](https://caddyserver.com/docs/caddyfile/options). The auto-HTTPS with Let's Encrypt is managed by default anyways. For further clarifications, let's move this to the forum.

Cited docs: <https://caddyserver.com/docs/caddyfile/options>

---

## 17. [#4786](https://github.com/caddyserver/caddy/issues/4786) — I followed the Getting Started steps and don't get "Hello, world!" instead I get 404

*2022-05-14 · answered by francislavoie · closed as completed*

**Question**

> Version
> 
> ```
> v2.5.1 h1:bAWwslD1jNeCzDa+jDCNwb8M3UJ2tPa8UZFFzPVmGKs=
> ```
> 
> Caddyfile
> ```
> {
> 	auto_https off
> }
> :80 {
> 	respond "Hello World"
> }
> :5005 {
> 	respond "Hello Ghost"
> }
> :8081 {
> 	reverse_proxy 127.0.0.1:5005
> }
> ```
> Start
> ```
> caddy start
> ```
> Output config
> ```
> {
>   "apps": {
>     "http": {
>       "servers": {
>         "srv0": {
>           "automatic_https": { "disable": true },
>           "listen": [":5005"],
>           "routes": [
>             {
>               "handle": [
>                 { "body": "Hello Ghost", "handler": "static_response" }
>               ]
>             }
>           ]
>         },
>         "srv1": {
>           "automatic_https": { "disable": true },
>           "listen": [":80"],
>           "routes": [
>             {
>               "handle": [
>                 { "body": "Hello World", "handler": "static_response" }
>               ]
>             }
>           ]
>         },
>         "srv2": {
>           "automatic_https": { "disable": true },
>           "listen": [":8081"],
>           "routes": [
>             {
>               "handle": [
>                 {
>                   "handler": "reverse_proxy",
>                   "upstreams": [{ "dial": "127.0.0.1:5005" }]
>                 }
>               ]
>             }
>           ]
>         }
>       }
>     }
>   }
> }
> 
> ```
> Tested with curl:
> ```
> curl -v localhost
> *   Trying 127.0.0.1:80...
> * TCP_NODELAY set
> * Connected to localhost (127.0.0.1) port 80 (#0)
> > GET / HTTP/1.1
> > Host: localhost
> > User-Agent: curl/7.68.0
> > Accept: */*
> >
> * Mark bundle as not supporting multiuse
> < HTTP/1.1 404 Not Found
> < Content-Type: text/plain; charset=utf-8
> < X-Content-Type-Options: nosniff
> < Date: Sat, 14 May 2022 07:14:02 GMT
> < Content-Length: 19
> <
> 404 page not found
> * Connection #0 to host localhost left intact
> ```
> 
> ```
>  curl -v localhost:5005
> *   Trying 127.0.0.1:5005...
> * TCP_NODELAY set
> * Connected to localhost (127.0.0.1) port 5005 (#0)
> > GET / HTTP/1.1
> > Host: localhost:5005
> > User-Agent: curl/7.68.0
> > Accept: */*
> >
> * Mark bundle as not supporting multiuse
> < HTTP/1.1 200 OK
> < Server: Caddy
> < Date: Sat, 14 May 2022 07:15:33 GMT
> < Content-Length: 11
> <
> * Connection #0 to host localhost left intact
> Hello Ghost
> ```
> ```
> lsof -i:80
> COMMAND   PID USER   FD   TYPE DEVICE SIZE/OFF NODE NAME
> caddy   18965 root    7u  IPv6 165278      0t0  TCP *:http (LISTEN)
> ```

**Reference answer**

> I don't think you've connected to Caddy; I don't see `Server: Caddy` in there.
> 
> Do you have Apache or nginx running and listening on port 80 as well, or something? (I'm not sure how Caddy started and bound to port 80 if so, but alas).
> 
> This doesn't seem like an issue with Caddy, but something weird with your system or networking setup.

---

## 18. [#4284](https://github.com/caddyserver/caddy/issues/4284) — Caddy error obtaining home directory, please define environment variable HOME.

*2021-08-17 · answered by mholt · closed as completed*

**Question**

> Enviorment：
>                      alpine:edge
>                      dockerfile deploy container
> 
> Caddy version:
>                     v2.4.3 h1:Y1FaV2N4WO3rBqxSYA8UZsZTQdN+PwcoOcAiZTM8C0I=
> 
> Error log:
> 
> ```
> {"level":"warn","ts":1629167856.1931417,"msg":"unable to determine directory for user configuration; falling back to current directory","error":"neither $XDG_CONFIG_HOME nor $HOME are defined"}
> Error obtaining home directory, please define environment variable HOME.
> ```
> 
> Current config (I have deleted parts of the files for confidentiality reasons):
> 
> ```
> :$PORT
> 
> root * ******
> file_server browse
> 
> tls internal
> 
> header {
>     Permissions-Policy interest-cohort=()
>     Strict-Transport-Security max-age=31536000;
>     X-Robots-Tag none
>     X-Content-Type-Options nosniff
>     X-Frame-Options DENY
>     Referrer-Policy no-referrer-when-downgrade
> }
> 
> basicauth ****** {
>     ****** ******
> }
> 
> @websocket_****** {
>     header Connection *Upgrade*
>     header Upgrade    websocket
>     path ******
> }
> reverse_proxy @websocket****** ******
> ```

**Reference answer**

> Thanks for your question, and we're glad that you're using Caddy! So far, this doesn't look like a bug in Caddy. It looks more like a question about how to use Caddy rather than a bug report or feature request.
> 
> Since this issue tracker is reserved for actionable development items, I'm going to close this, but we have a [community forum at caddy.community](https://caddy.community) where more people will be exposed to your question, including people who may be more expert or experienced than I am with the specific issue you're facing. I hope you'll ask your question there. The Help category in the forum even provides a template you can fill out.
> 
> If I'm wrong, and this does turn out to be a bug after further investigation, we can reopen this. Thanks for understanding!

---

## 19. [#5799](https://github.com/caddyserver/caddy/issues/5799) — Trusted proxies doesnt set in some cases

*2023-09-04 · answered by francislavoie · closed as not_planned*

**Question**

> Hey all thanks for all your hard work!
> 
> We have a log processor that detects malicious behaviors within logs https://www.crowdsec.net/ , we are upgrading the parser to support `client_ip` as that will be set if the user has a trusted proxy. However, we are hitting a slight issue, when the user is upgraded from http -> https they get a response 308 permanent upgrade, however, the log does not replace the `client_ip` correctly.
> 
> Here a log extract to show the trusted proxies and the subsequent logs:
> 
> ```
> [":80"],"routes":[{},{}],"logs":{"logger_names":{"*":"log0"}}},"srv0":{"listen":[":443"],"routes":[{"handle":[{"handler":"subroute","routes":[{"handle":[{"body":"Hello, world!","handler":"static_response"}]}]}],"terminal":true}],"tls_connection_policies":[{}],"automatic_https":{},"trusted_proxies":{"ranges":["192.168.0.0/16","172.16.0.0/12","10.0.0.0/8","127.0.0.1/8","fd00::/8","::1"],"source":"static"},"logs":{"logger_names":{"*":"log0"}}}}}}
> {"level":"info","ts":1693838953.3188682,"logger":"http.log.access","msg":"handled request","request":{"remote_ip":"172.17.0.1","remote_port":"47658","client_ip":"172.17.0.1","proto":"HTTP/1.0","method":"GET","host":"127.0.0.1:8080","uri":"/","headers":{"X-Forwarded-Port":["80"],"User-Agent":["curl/7.74.0"],"Accept":["*/*"],"Forwarded":["for=\"[::1]\""],"X-Forwarded-For":["::1"],"X-Forwarded-Proto":["http"],"Connection":["close"],"X-Real-Ip":["::1"],"X-Forwarded-Host":["localhost"]}},"bytes_read":0,"user_id":"","duration":0.000024273,"size":0,"status":308,"resp_headers":{"Location":["https://127.0.0.1/"],"Content-Type":[],"Server":["Caddy"],"Connection":["close"]}}
> {"level":"info","ts":1693838953.655273,"logger":"http.log.access","msg":"handled request","request":{"remote_ip":"172.17.0.1","remote_port":"47668","client_ip":"172.17.0.1","proto":"HTTP/1.0","method":"GET","host":"127.0.0.1:8080","uri":"/","headers":{"User-Agent":["curl/7.74.0"],"X-Forwarded-For":["::1"],"X-Forwarded-Proto":["http"],"Forwarded":["for=\"[::1]\""],"X-Forwarded-Host":["localhost"],"X-Forwarded-Port":["80"],"Accept":["*/*"],"Connection":["close"],"X-Real-Ip":["::1"]}},"bytes_read":0,"user_id":"","duration":0.000020065,"size":0,"status":308,"resp_headers":{"Server":["Caddy"],"Connection":["close"],"Location":["https://127.0.0.1/"],"Content-Type":[]}}
> {"level":"info","ts":1693838953.9817054,"logger":"http.log.access","msg":"handled request","request":{"remote_ip":"172.17.0.1","remote_port":"47682","client_ip":"172.17.0.1","proto":"HTTP/1.0","method":"GET","host":"127.0.0.1:8080","uri":"/","headers":{"Forwarded":["for=\"[::1]\""],"X-Forwarded-Port":["80"],"Accept":["*/*"],"Connection":["close"],"X-Real-Ip":["::1"],"X-Forwarded-For":["::1"],"X-Forwarded-Proto":["http"],"X-Forwarded-Host":["localhost"],"User-Agent":["curl/7.74.0"]}},"bytes_read":0,"user_id":"","duration":0.000019256,"size":0,"status":308,"resp_headers":{"Server":["Caddy"],"Connection":["close"],"Location":["https://127.0.0.1/"],"Content-Type":[]}}
> ```
> 
> Shouldn't the `client_ip` always be set correctly even if the request was just a redirect? it means that our log processor could hit an issue if a user just ignores the redirects and keep spamming URL's.
> 
> Here is the example Caddyfile I was using with NGINX as the upstream proxy just for testing:
> 
> ```
> {
>   debug
>   servers {
>     trusted_proxies static private_ranges
>   }
> }
> * {
>   respond "Hello, world!"
>   log {
>     output stdout
>   }
> }
> ```
> 
> Nginx config:
> 
> ```
> # Connection header for WebSocket reverse proxy
> map $http_upgrade $connection_upgrade {
>   default upgrade;
>   ""      close;
> }
> map $remote_addr $proxy_forwarded_elem {
>   # IPv4 addresses can be sent as-is
>   ~^[0-9.]+$        "for=$remote_addr";
>   # IPv6 addresses need to be bracketed and quoted
>   ~^[0-9A-Fa-f:.]+$ "for=\"[$remote_addr]\"";
>   # Unix domain socket names cannot be represented in RFC 7239 syntax
>   default           "for=unknown";
> }
> map $http_forwarded $proxy_add_forwarded {
>   # If the incoming Forwarded header is syntactically valid, append to it
>   "~^(,[ \\t]*)*([!#$%&'*+.^_`|~0-9A-Za-z-]+=([!#$%&'*+.^_`|~0-9A-Za-z-]+|\"([\\t \\x21\\x23-\\x5B\\x5D-\\x7E\\x80-\\xFF]|\\\\[\\t \\x21-\\x7E\\x80-\\xFF])*\"))?(;([!#$%&'*+.^_`|~0-9A-Za-z-]+=([!#$%&'*+.^_`|~0-9A-Za-z-]+|\"([\\t \\x21\\x23-\\x5B\\x5D-\\x7E\\x80-\\xFF]|\\\\[\\t \\x21-\\x7E\\x80-\\xFF])*\"))?)*([ \\t]*,([ \\t]*([!#$%&'*+.^_`|~0-9A-Za-z-]+=([!#$%&'*+.^_`|~0-9A-Za-z-]+|\"([\\t \\x21\\x23-\\x5B\\x5D-\\x7E\\x80-\\xFF]|\\\\[\\t \\x21-\\x7E\\x80-\\xFF])*\"))?(;([!#$%&'*+.^_`|~0-9A-Za-z-]+=([!#$%&'*+.^_`|~0-9A-Za-z-]+|\"([\\t \\x21\\x23-\\x5B\\x5D-\\x7E\\x80-\\xFF]|\\\\[\\t \\x21-\\x7E\\x80-\\xFF])*\"))?)*)?)*$" "$http_forwarded, $proxy_forwarded_elem";
>   # Otherwise, replace it
>   default "$proxy_forwarded_elem";
> }
> location / {
>   proxy_pass http://127.0.0.1:8080; ## Caddy server within docker
>   proxy_set_header Upgrade           $http_upgrade;
>   proxy_set_header Connection        $connection_upgrade;
>   proxy_set_header X-Real-IP         $remote_addr;
>   proxy_set_header Forwarded         $proxy_add_forwarded;
>   proxy_set_header X-Forwarded-For   $proxy_add_x_forwarded_for;
>   proxy_set_header X-Forwarded-Proto $scheme;
>   proxy_set_header X-Forwarded-Host  $host;
>   proxy_set_header X-Forwarded-Port  $server_port;
> }
> ```
> 
> Then we can just `curl http://localhost` we will get `308` redirect but the log wont set the IP correctly as it did come from upstream proxy.

**Reference answer**

> See https://caddyserver.com/docs/caddyfile/options#name. `servers` only applies to servers that actually appear in the config, so it will not apply to the HTTP server used for redirects unless you have it explicitly appear in the config.
> 
> Also `*` doesn't make sense as a site address, I suggest you change that. See https://caddyserver.com/docs/caddyfile/concepts#addresses

Cited docs: <https://caddyserver.com/docs/caddyfile/concepts#addresses>, <https://caddyserver.com/docs/caddyfile/options#name.>

---

## 20. [#4512](https://github.com/caddyserver/caddy/issues/4512) — Docs: please document how to migrate the `without` subdirective

*2022-01-07 · answered by mholt · closed as completed*

**Question**

> https://caddyserver.com/docs/v2-upgrade#proxy
> 
> > The `without` subdirective has been removed because rewrite hacks are no longer necessary in v2 thanks to improved matcher support.
> 
> I could not figure out how to migrate the following snippet from v1 to v2
> 
> ```
> proxy /prefix/ https://example.com/ {
>     without /prefix
> }
> ```

**Reference answer**

> The words "rewrite hacks" are a link to how to perform rewrites in v2.
> 
> You can strip path prefixes using the `uri` directive: https://caddyserver.com/docs/caddyfile/directives/uri
> 
> Or `handle_path` which does this implicitly for you: https://caddyserver.com/docs/caddyfile/directives/handle_path
> 
> Hope that helps!
> 
> In the future, please ask your usage questions at https://caddy.community where more people will be able to see your question :)

Cited docs: <https://caddyserver.com/docs/caddyfile/directives/handle_path>, <https://caddyserver.com/docs/caddyfile/directives/uri>

---

## 21. [#5561](https://github.com/caddyserver/caddy/issues/5561) — Failed to load module script by reverse_proxy

*2023-05-31 · answered by francislavoie · closed as completed*

**Question**

> Failed to load module script by reverse_proxy 
> ![QQ截图20230531130653](https://github.com/caddyserver/caddy/assets/24885976/8aa475c7-6b4c-43c8-ac06-9c76842473aa)
> 
>  
>  version: v2.6.4 h1:2hwYqiRwk1tf3VruhMpLcYTg+11fCdr8S3jhNAdnPy8=
> proxy info: asp.net core 7.0  angular 15
> 
> index.html
> ```
> <body>
>   <app-root></app-root>
>   <div class="preloader"><div class="cs-loader"><div class="cs-loader-inner"><label>	●</label><label>	●</label><label>	●</label><label>	●</label><label>	●</label><label>	●</label></div></div></div>
> <script src="runtime.c37b31f93a5ee89c.js" type="module"></script><script src="polyfills.d378186897897a84.js" type="module"></script><script src="scripts.52ec69129d240dd1.js" defer></script><script src="main.76c7a6ffc9796fe1.js" type="module"></script>
> 
> </body>
> ```
> 
> 
> config file
> ```
> localhost:8010 {
>   encode gzip
> 
>   reverse_proxy / localhost:5000 {
>     header_up Upgrade {>Upgrade}
>     header_up Connection {>Connection}
>     header_up Host {host}
>   }
> 
>   reverse_proxy /myHub/* localhost:5000 {
>     transport http {
>       versions 1.1
>       compression off
>     }
>     header_up Connection {>Connection}
>     header_up Upgrade {>Upgrade}
>     header_up Host {host}
>   }
> 
>   log {
>     output file access.log {
>       roll_size 10MiB
>       roll_keep 3
>       roll_keep_for 72h
>     }
>   }
> }
> 
> ```

**Reference answer**

> `reverse_proxy /` only matches exactly `/`. 
> 
> Remove all the options to `reverse_proxy`, many of those are Caddy v1 syntax, and none of them are useful for you. Simplify your config to this (the rest is useless):
> 
> ```
> localhost:8010 {
> 	encode gzip
> 	reverse_proxy localhost:5000
> 	log {
> 		output file access.log {
> 			roll_size 10MiB
> 			roll_keep 3
> 			roll_keep_for 72h
> 		}
> 	}
> }
> ```

---

## 22. [#5286](https://github.com/caddyserver/caddy/issues/5286) — caddy does Dynamic proxy configuration exist?

*2023-01-05 · answered by mholt · closed as not_planned*

**Question**

> caddy does Dynamic proxy configuration exist?
> 
> nginx config 
> 
> ```
>   server {
>     listen 80;
>     server_name _;
>     location / {
>         default_type text/plain;
>         if ($http_p_ip = "") {
>             return 400 "please set http header p-ip\n";
>         }
>         if ($http_p_host = "") {
>             return 400 "please set http header p-host\n";
>         }
>         # return 200 "p-host: $http_p_host\np-ip: $http_p_ip\n";
>         proxy_set_header Host $http_p_host;
>         proxy_pass $http_p_ip;
>      }
>   }
> ```
> 
> test bash curl
> 
> ```
> curl 127.0.0.1:80 --header "p-host: www.baidu.com" --header "p-ip: http://180.97.34.96"
> ```

**Reference answer**

> Thanks for your question, and we're glad that you're using Caddy! So far, this doesn't look like a bug in Caddy. It looks more like a question about how to use Caddy rather than a bug report or feature request.
> 
> Since this issue tracker is reserved for actionable development items, I'm going to close this, but we have a [community forum at caddy.community](https://caddy.community) where more people will be exposed to your question, including people who may be more expert or experienced than I am with the specific issue you're facing. I hope you'll ask your question there. The Help category in the forum even provides a template you can fill out.
> 
> If I'm wrong, and this does turn out to be a bug after further investigation, we can reopen this. Thanks for understanding!

---

## 23. [#6039](https://github.com/caddyserver/caddy/issues/6039) — caddy reload always points to the default file name

*2024-01-13 · answered by francislavoie · closed as not_planned*

**Question**

> cat compose.yaml
> ```
> version: '3.9'
> services:
>   caddy:
>     container_name: caddy
>     image: caddy:latest
>     restart: always
>     tty: true
>     networks:
>       current:
>     ports:
>       - 80:80/tcp
>       - 443:443/tcp
>       - 443:443/udp
>     healthcheck:
>       test: ["CMD", "wget", "--no-verbose", "--tries=1", "--spider", "http://localhost:2019/metrics"]
>       start_period: 60s
>       interval: 10s
>       timeout: 5s
>       retries: 3
>     volumes:
>       - /data/caddy/html:/srv
>       - /data/caddy/data:/data/caddy
>       - /data/caddy/config:/etc/caddy/config
>     environment:
>       - TZ=Asia/Shanghai
>       - UMASK=022
>       - PUID=0
>       - PGID=0
>     cap_add:
>       - NET_ADMIN
>     command:
>         caddy run --config /etc/caddy/config --adapter caddyfile
> networks:
>   current:
>     name: current
>     driver: bridge
> ```
> According to the normal caddy reload method, it should be "docker exec -w /etc/caddy caddy caddy reload".
> But I changed the default Caddyfile and executing "caddy reload" would point to a non-existent configuration file, causing the server to stop running.
> He didn't read the configuration file (config) that my caddy ran, but read the default file name in the folder, which I think is an unreasonable place.
> 
> >INFO    http    servers shutting down with eternal grace period
> >INFO    autosaved config (load with --resume flag)      {"file": "/config/caddy/autosave.json"}
> >INFO    admin.api       load complete
> >INFO    admin   stopped previous server {"address": "localhost:2019"}

**Reference answer**

> Then you should be reloading using the systemd command, not the caddy command. See https://caddyserver.com/docs/running#using-the-service
> 
> 
> Like I said, Caddy has no memory of the original `--config` because it gets transformed to JSON. You must always make sure that the argument to `caddy reload` if you choose to use it points to the config file you want to push to Caddy (working directory, or `--config`).
> 
> 
> Not at all. `caddy stop` sends an API call which shuts down the server. `caddy start` starts a process in the background (not managed by any process manager).
> 
> `caddy reload` sends an API call to the running Caddy server if the API is reachable (default `localhost:2019`) with the new config, and a config reload occurs if the pushed config is different than the currently running one.
> 
> You should never use `caddy start/stop` if you're running Caddy as a systemd service or in a Docker container.

Cited docs: <https://caddyserver.com/docs/running#docker-compose>, <https://caddyserver.com/docs/running#using-the-service>

---

## 24. [#4116](https://github.com/caddyserver/caddy/issues/4116) — [Question] Reverse Proxy Unavailable handling

*2021-04-15 · answered by mholt · closed as completed*

**Question**

> Hello guys,
> 
> I have a question. I have a lot of reverse proxy entries. Something I would like is to provide a webpage or at least a message if a reverse proxy origin is unavailable.
> 
> I went searching and found this https://caddyserver.com/docs/caddyfile/directives/handle_errors assuming that unavailability would provide an error code.
> 
> This however appears not to be the case.
> Am I missing something or should I have gone at it some other way.
> 
> server: docker - caddy2 + cloudflare.
> 
> Sincerely,

**Reference answer**

> Thanks for your question, and we're glad that you're using Caddy! This looks more like a question about how to use Caddy rather than a bug report or feature request. Since this issue tracker is reserved for actionable development items, I'm going to close this, but we have a [community forum at caddy.community](https://caddy.community) where more people will be exposed to your question, including people who may be more expert or experienced with the specific question you're facing. I hope you'll ask your question there, and thanks for understanding!

---

## 25. [#4362](https://github.com/caddyserver/caddy/issues/4362) — Windows installer EXE doesn't run

*2021-09-27 · answered by mholt · closed as completed*

**Question**

> https://caddyserver.com/download
> select the default "Windows amd64"
> Download - Firefox says the file is 11MB
> Save the file - it is 33MB on disk
> try to launch the file any way - nothing happens

**Reference answer**

> Caddy is a command line application, you have to use the command prompt to run it or specify arguments from the Windows properties dialog when running it. Please refer to https://caddyserver.com/docs/getting-started
> 
> The file is compressed so the download will go faster, but Firefox decompresses it when it saves it to disk so you can use it.

Cited docs: <https://caddyserver.com/docs/getting-started>

---

## 26. [#3434](https://github.com/caddyserver/caddy/issues/3434) — caddy run in dir with index.html -> 404 page not found

*2020-05-20 · answered by francislavoie · closed as completed*

**Question**

> I am trying to run Caddy on a simple directory with an index.html on my Mac. Here is what happened:
> ```sh
> [ /tmp ] mkdir foo
> [ /tmp ] cd foo
> [ /tmp/foo ] cat > index.html
> <!DOCTYPE html>
> <html>
> <body>
> Foo
> </body>
> </html>
> ^D
> [ /tmp/foo ] caddy run
> 2020/05/20 20:29:32.076	INFO	admin	admin endpoint started	{"address": "tcp/localhost:2019", "enforce_origin": false, "origins": ["localhost:2019", "[::1]:2019", "127.0.0.1:2019"]}
> 2020/05/20 20:29:32.077	INFO	serving initial configuration
> ```
> Then I opened `http://localhost:2019` in Chrome. It showed a 404 message:
> <img width="389" alt="Screen Shot 2020-05-20 at 1 36 13 PM" src="https://user-images.githubusercontent.com/15530/82494776-f8543580-9a9e-11ea-9cfd-30258c70c5a6.png">
> 
> The log output from Caddy was this:
> ```
> 2020/05/20 20:29:40.438	INFO	admin.api	received request	{"method": "GET", "host": "localhost:2019", "uri": "/", "remote_addr": "127.0.0.1:53262", "headers": {"Accept":["text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,image/apng,*/*;q=0.8,application/signed-exchange;v=b3;q=0.9"],"Accept-Encoding":["gzip, deflate, br"],"Accept-Language":["en-US,en;q=0.9"],"Connection":["keep-alive"],"Cookie":["_ga=GA1.1.1994289232.1582593018; hubspotutk=52eded5ff5a9b86741cbddfba3339d43; __hstc=181257784.52eded5ff5a9b86741cbddfba3339d43.1582593018760.1582909657972.1583196685957.5; _hp2_id.1345820458=%7B%22userId%22%3A%22813665436306599%22%2C%22pageviewId%22%3A%2264679101397911%22%2C%22sessionId%22%3A%22916624541847206%22%2C%22identity%22%3Anull%2C%22trackerVersion%22%3A%224.0%22%7D; io=Yq4JP3fqga6ULeyYAAAE; Goland-e18ce701=a4b3df3e-d273-41f7-99a2-453f36c21c3f; fs_uid=rs.fullstory.com#V1260#5944946839011328:5498471834599424/1620369885"],"Sec-Fetch-Dest":["document"],"Sec-Fetch-Mode":["navigate"],"Sec-Fetch-Site":["none"],"Sec-Fetch-User":["?1"],"Upgrade-Insecure-Requests":["1"],"User-Agent":["Mozilla/5.0 (Macintosh; Intel Mac OS X 10_14_6) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/81.0.4044.138 Safari/537.36"]}}
> ```

**Reference answer**

> Hi! 
> 
> I think you misunderstood the documentation. `localhost:2019` is the admin API, not the endpoint at which Caddy is serving your site. Running `caddy run` on its own without a configuration will only start up the admin API, and will not give you a working site. The [Getting Started guide](https://caddyserver.com/docs/getting-started) should step you through this.

Cited docs: <https://caddyserver.com/docs/getting-started>

---

## 27. [#5215](https://github.com/caddyserver/caddy/issues/5215) — How to config my Caddfile （change nginx configuration  to caddy ）

*2022-11-22 · answered by mholt · closed as not_planned*

**Question**

> ## 1. Environment
> 
> ### 1a. Operating system and version
> 
> ```
> CentOS 7
> ```
> 
> 
> ### 1b. Caddy version (run `caddy version` or paste commit SHA)
> 
> ```
> v2.6.2 h1:wKoFIxpmOJLGl3QXoo6PNbYvGW4xLEgo32GPBEjWL8o=
> ```
> 
> 
> ### 1c. Go version (if building Caddy from source; run `go version`)
> 
> ```
> paste here
> ```
> 
> 
> ## 2. Description
> 
> ### 2a. What happens (briefly explain what is wrong)
> 
> 1). how to visit my project by directory
> 
> for  example  , visit  the website ，https://localhost/admin， browse admin projet,
>  
> visit  the website ，https://localhost/app， browse app projet.
> 
> 2). how to  implement such proxy
> 
> nginx configuration
> 
> ```shell
>           location /nacos {              
>               proxy_pass http://127.0.0.1:8848/nacos;
>           }
> 
> ```
> 
> 
> ### 2b. Why it's a bug (if it's not obvious)
> 
> 
> 
> 
> ### 2c. Log output
> 
> ```
> paste terminal output or logs here
> ```
> 
> 
> 
> ### 2d. Workaround(s)
> 
> 
> 
> 
> ### 2e. Relevant links
> 
> 
> 
> 
> ## 3. Tutorial (minimal steps to reproduce the bug)

**Reference answer**

> Thanks for your question, and we're glad that you're using Caddy! So far, this doesn't look like a bug in Caddy. It looks more like a question about how to use Caddy rather than a bug report or feature request.
> 
> Since this issue tracker is reserved for actionable development items, I'm going to close this, but we have a [community forum at caddy.community](https://caddy.community) where more people will be exposed to your question, including people who may be more expert or experienced than I am with the specific issue you're facing. I hope you'll ask your question there. The Help category in the forum even provides a template you can fill out.
> 
> If I'm wrong, and this does turn out to be a bug after further investigation, we can reopen this. Thanks for understanding!

---

## 28. [#5402](https://github.com/caddyserver/caddy/issues/5402) — "no upstreams available" when healthcheck used in php_fastcgi

*2023-02-26 · answered by francislavoie · closed as completed*

**Question**

> ## 1. Environment
> 
> ### 1a. Operating system and version
> 
> ```
> alpine 3.17.2
> ```
> 
> ### 1b. Caddy version (run `caddy version` or paste commit SHA)
> 
> ```
> v2.6.4 h1:2hwYqiRwk1tf3VruhMpLcYTg+11fCdr8S3jhNAdnPy8=
> ```
> 
> ### 1c. Go version (if building Caddy from source; run `go version`)
> 
> ```
> n/a
> ```
> 
> ## 2. Description
> 
> ### 2a. What happens (briefly explain what is wrong)
> 
> I'm trying https://github.com/caddyserver/caddy/issues/5281 on my prod and I get a 503 error if I access to the page from the browser while caddy is iterating heathchecks.
> 
> ### 2b. Why it's a bug (if it's not obvious)
> 
> 503 response
> 
> ### 2c. Log output
> 
> ```json
> {
>     "ts": 1677436806.2188864,
>     "err_id": "iq5jrxxqh",
>     "logger": "http.log.error",
>     "duration": 0.00016863,
>     "status": 503,
>     "level": "error",
>     "err_trace": "reverseproxy.(*Handler).proxyLoopIteration (reverseproxy.go:547)",
>     "msg": "no upstreams available"
> }
> ```
> 
> ### 2d. Workaround(s)
> 
> n/a
> 
> ### 2e. Relevant links
> 
> n/a
> 
> ## 3. Tutorial (minimal steps to reproduce the bug)
> 
> <details>
> <summary>Dockerfile</summary>
> 
> ```Dockerfile
> #syntax=docker/dockerfile:1.4
> 
> FROM php:8.2-fpm-alpine AS app_php
> RUN mkdir -p /var/run/php
> 
> RUN apk add caddy
> 
> ADD https://github.com/just-containers/s6-overlay/releases/download/v3.1.2.1/s6-overlay-noarch.tar.xz /tmp
> RUN tar -C / -Jxpf /tmp/s6-overlay-noarch.tar.xz
> ADD https://github.com/just-containers/s6-overlay/releases/download/v3.1.2.1/s6-overlay-x86_64.tar.xz /tmp
> RUN tar -C / -Jxpf /tmp/s6-overlay-x86_64.tar.xz
> 
> COPY <<EOF /etc/services.d/caddy/run
> #!/command/with-contenv sh
> caddy run --config /etc/caddy/Caddyfile --adapter caddyfile
> EOF
> RUN chmod +x /etc/services.d/caddy/run
> 
> COPY <<EOF /etc/services.d/php-fpm/run
> #!/command/with-contenv sh
> sleep 10
> php-fpm
> EOF
> RUN chmod +x /etc/services.d/php-fpm/run
> 
> COPY <<EOF /usr/local/etc/php-fpm.d/zz-docker.conf
> [global]
> daemonize = no
> 
> [www]
> listen = /var/run/php/php-fpm.sock
> listen.mode = 0666
> ping.path = /ping
> EOF
> 
> COPY <<EOF /etc/caddy/Caddyfile
> {
>     auto_https disable_redirects
> }
> :80,
> :443
> log
> route {
>     root * /srv/app/public
>     php_fastcgi unix//var/run/php/php-fpm.sock {
>         health_uri /ping
>         health_interval 1s
>     }
>     file_server
> }
> EOF
> 
> COPY <<EOF /srv/app/public/index.php
> <?php echo "hello";
> EOF
> 
> ENTRYPOINT ["/init"]
> 
> ```
> 
> </details>
> 
> 
> Build and run :
> 
> ```
> $ COMPOSE_DOCKER_CLI_BUILD=1 DOCKER_BUILDKIT=1 docker build . -t caddy-heathcheck-php
> $ docker run --rm -it -p 80:80 caddy-heathcheck-php sh
> ```
> 
> Run the curl in the next 10 seconds :
> 
> ```
> curl http://localhost/index.php
> ```

**Reference answer**

> Thanks for opening an issue! We'll look into this.
> 
> It's not immediately clear to us what is going on, so we'll need your help to understand it better.
> 
> Ideally, we need to be able to reproduce the bug _in the most minimal way possible_. This allows us to write regression tests to verify the fix is working. If we can't reproduce it, then you'll have to test our changes for us until it's fixed -- and then we can't add test cases, either.
> 
> I've attached a template below that will help make this easier and faster! It will ask for some information you've already provided; that's OK, just fill it out the best you can. :+1:
> 
> I've also included some helpful tips below the template. Feel free to let me know if you have any questions!
> 
> Thank you again for your report, we look forward to resolving it!
> 
> ## Template
> 
> <pre><code>## 1. Environment
> 
> ### 1a. Operating system and version
> 
> ```
> paste here
> ```
> 
> 
> ### 1b. Caddy version (run `caddy version` or paste commit SHA)
> 
> ```
> paste here
> ```
> 
> 
> ### 1c. Go version (if building Caddy from source; run `go version`)
> 
> ```
> paste here
> ```
> 
> 
> ## 2. Description
> 
> ### 2a. What happens (briefly explain what is wrong)
> 
> 
> 
> 
> ### 2b. Why it's a bug (if it's not obvious)
> 
> 
> 
> 
> ### 2c. Log output
> 
> ```
> paste terminal output or logs here
> ```
> 
> 
> 
> ### 2d. Workaround(s)
> 
> 
> 
> 
> ### 2e. Relevant links
> 
> 
> 
> 
> ## 3. Tutorial (minimal steps to reproduce the bug)
> 
> 
> 
> 
> </code></pre>
> 
> ## Helpful tips
> 
> 1. **Environment**: Please fill out your OS and Caddy versions, even if you don't think they are relevant. (They are _always_ relevant.) If you built Caddy from source, provide the commit SHA and specify your exact Go version.
> 
> 2. **Description:** Describe at a high level what the bug is. What happens? Why is it a bug? Not all bugs are obvious, so convince readers that it's actually a bug.
> 	- **2c) Log output:** Paste terminal output and/or complete logs in a code block. [DO NOT REDACT INFORMATION except for credentials.](https://caddy.community/t/how-to-get-help-with-caddy-more-effectively/5222)
> 	- **2d) Workaround:** What are you doing to work around the problem in the meantime? This can help others who encounter the same problem, until we implement a fix.
> 	- **2e) Relevant links:** Please link to any related issues, pull requests, docs, and/or discussion. This can add crucial context to your report.
> 
> 3. **Tutorial:** What are the _minimum required specific steps_ someone needs to take in order to experience the same bug? Your goal here is to make sure that anyone else can have the same experience with the bug as you do. You are writing a tutorial, so make sure to carry it out yourself before posting it. Please:
> 	- Start with an empty config. Add _only_ the lines/parameters that are _absolutely required_ to reproduce the bug.
> 	- Do not run Caddy inside containers.
> 	- Run Caddy manually in your terminal; do not use systemd or other init systems.
> 	- If making HTTP requests, avoid web browsers. Use a simpler HTTP client instead, like `curl`.
> 	- Do not redact any information from your config (except credentials). Domain names are public knowledge and [often necessary for quick resolution of an issue](https://caddy.community/t/how-to-get-help-with-caddy-more-effectively/5222)!
> 	- Note that ignoring this advice may result in delays, or even in your issue being closed. 😞 Only actionable issues are kept open, and if there is not enough information or clarity to reproduce the bug, then the report is not actionable.
> 
> Example of a tutorial:
> 
> <blockquote>Create a config file:
> 
> ```
> { ... }
> ```
> 
> Open terminal and run Caddy:
> 
> ```
> $ caddy ...
> ```
> 
> Make an HTTP request:
> 
> ```
> $ curl ...
> ```
> 
> Notice that the result is ___ but it should be ___.</blockquote>

Cited docs: <https://caddyserver.com/docs/caddyfile/directives/reverse_proxy#lb_try_duration>

---

## 29. [#6851](https://github.com/caddyserver/caddy/issues/6851) — Unable to utilise xCaddy and Souin with Redis storage.

*2025-02-19 · answered by mohammed90 · closed as not_planned*

**Question**

> ```
>     cache {
>         ttl 2h
>         redis {
>             url 4b96omey8.dragonflydb.cloud:6385
>             configuration {
>                InitAddress 4b96omey8.dragonflydb.cloud:6385
>                Username default
>                Password pw4dgv0ezqx3
>             }
>         }
>         cache_name Caddy
>         default_cache_control "public, max-age=7200"
>         allowed_http_verbs GET HEAD
>     }
> ```
> 
> `2025/02/19 20:41:51.594 WARN    http.handlers.cache     You're running Souin with the default storage that is not optimized and for development purpose. We recommend to use at least one of the storages from https://github.com/darkweak/storages`
> 
> ```
> # Final stage with Caddy
> FROM caddy:2.9.1-builder-alpine AS builder
> 
> RUN xcaddy build \
>     --with github.com/darkweak/souin/plugins/caddy \
>     --with github.com/darkweak/storages/redis/caddy
> 
> 
> FROM caddy:2.9.1-builder-alpine
> 
> COPY --from=builder /usr/bin/caddy /usr/bin/caddy
> ```

**Reference answer**

> Thanks for your question, and we're thrilled that you're using Caddy! This looks more like a question about how to use Caddy rather than a bug report or feature request. Since this issue tracker is reserved for actionable development items, I'm going to close this, but we have a [community forum](https://caddy.community) where more people will be exposed to your question, including people who may be more expert or experienced with the specific question you're facing. I hope you'll ask your question there, and thanks for understanding!

---

## 30. [#3544](https://github.com/caddyserver/caddy/issues/3544) — Why validate scheme and port?

*2020-07-03 · answered by francislavoie · closed as completed*

**Question**

> caddy validates scheme (https/http) against the configured port (80/443) here https://github.com/caddyserver/caddy/blob/4b10ae5ce6c930b5acd46cb5c569481f349e336c/modules/caddyhttp/reverseproxy/caddyfile.go#L127
> 
> I was wondering if you'd consider relaxing this validation? I love caddy's simplified syntax for reverse proxying (compared to nginx's), but due to some constraints, I happen to need to proxy to an upstream listening on port 443 without https.

**Reference answer**

> If you really must, you can adapt your Caddyfile config to JSON and change the port there, then run using JSON instead, since this validation check only happens in the Caddyfile adapter (haven't double-checked the code but I think that's true).
> 
> I don't think it really makes sense to allow absurd scheme/port combinations, all this check does it prevent people from shooting themselves in the foot for the 99% case. I really can't think of a single good reason for running http on port 443.

---
