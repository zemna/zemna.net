---
title: "Chrome Plans to Distrust Some Certificate Chains on March 15. Which CA Key Sits Above Your Site?"
date: 2026-12-07T07:00:00+07:00
draft: false
slug: "chrome-p256-ca-keys-march-15-check-your-chain"
description: "Chrome intends to stop trusting ECDSA P-256 CA keys on March 15, 2027. A short chain checker, a throwaway lab to prove it works, and what it found on my own site."
topics: ["devops"]
tags: ["chrome", "tls", "certificates", "ecdsa", "p-256", "openssl", "lets-encrypt", "zerossl", "cloudflare"]
cover: /covers/chrome-p256-ca-keys-march-15-check-your-chain.png
seo:
  primaryQuery: "chrome p-256 ca distrust march 2027"
  secondaryQueries:
    - "how to check certificate chain key type openssl"
    - "chrome ECDSA P-256 intermediate CA distrust"
    - "Google Trust Services WE1 P-256"
---

On Dec 3, 2026, the Chrome Security Team wrote that "as of March 15, 2027, Chrome intends to stop trusting Certification Authority (CA) keys using ECDSA P-256 (secp256r1)." After that date, Chrome will show a full-page warning to visitors of sites whose certificates chain to such a CA.

The sentence that matters for you is the second one: websites whose certificates chain to a P-256 CA "will need a new certificate." Not websites that use a P-256 key. Websites that sit *under* a CA that does.

That is a detail a junior developer misses on first read, because the certificate you handle every day is your own, and your own is not the one in question. So I did the obvious thing before writing anything: I ran a check against my own site. It found a P-256 CA key in the chain of zemna.net. Whether that matters is the interesting part, and this post is about how to run the same check on your own domains in five minutes.

The experience-based judgment I will keep repeating is simple: the question is not whether your certificate is fine today, it is whether the chain above it is still accepted on the day the rule starts.

<!--more-->

## What Chrome actually said

Here is the announcement, trimmed to what a developer can act on. I read the page itself this morning, not a summary of it.

- Date: March 15, 2027. That is 98 days after this post.
- The word is "intends." Chrome announced a plan, not a shipped change.
- Scope: CA keys using ECDSA P-256 (secp256r1).
- Effect: sites whose certificates chain to a P-256 CA need a new certificate from a CA that does not use a P-256 key. After the date, a full-page interstitial.
- What operators should do: "check if any certificate in their chain has an ECDSA P-256 CA key," and if so "work with their CA or hosting provider to acquire and install a replacement certificate before March 15, 2027."
- A separate nudge: Google "strongly" encourages moving your own server's keys off P-256 and adopting the hybrid key exchange X25519MLKEM768.

What the announcement does not say matters just as much. It does not list which CAs are affected, beyond saying Google has communicated with all CAs using impacted keys. It does not say which Chrome versions or platforms enforce this, or whether an enterprise policy can override it. I will not guess at those.

## Chain, key, and who owns what

A certificate chain has three levels. Your server normally sends the first two, and the browser already has the third in its trust store.

| Level | What it is | Who controls it | Chrome's rule looks at |
|---|---|---|---|
| Leaf | Your site's certificate (`CN=yourdomain.com`) | You, or your host | Not the trigger by itself |
| Intermediate | A CA certificate that signed your leaf | Your certificate authority | Yes, its key type |
| Root | The CA's anchor, shipped in the browser | The CA and the root program | Yes, its key type |

Two keys can both be "P-256" and still be different problems. The key in your leaf is yours to choose, and Chrome's separate advice is only a recommendation. The key in the intermediate or root above you is the CA's, and you cannot change it. The only thing you control is which CA, and therefore which chain, your host gives you.

ZeroSSL, a certificate authority, puts it plainly on its status page: the change "concerns the keys of the CAs in your certificate chain, not the key of your own certificate."

![Diagram of the zemna.net certificate chain: a leaf for zemna.net with a P-256 key, the intermediate WE1 with a P-256 key, flagged, and GTS Root R4 with a P-384 key.](/img/chrome-p256-ca-keys-march-15-check-your-chain-1.png)

## The check most people run, and why it is not enough

The usual command to look at a certificate prints the leaf and stops. Here it is against my own site:

```bash
openssl s_client -connect zemna.net:443 -servername zemna.net </dev/null 2>/dev/null \
  | openssl x509 -noout -subject -issuer -text \
  | grep -E "subject=|issuer=|Public Key Algorithm|ASN1 OID"
```

Real output from this morning:

```text
subject=CN=zemna.net
issuer=C=US, O=Google Trust Services, CN=WE1
            Public Key Algorithm: id-ecPublicKey
                ASN1 OID: prime256v1
```

`prime256v1` is OpenSSL's name for P-256. A quick reading says "my key is P-256, Chrome is deprecating P-256, uh oh." That reading is wrong, and the opposite wrong reading is just as easy: "my leaf is fine, so I am fine." The command only looked at the leaf. The question is about the certificates above it.

To see every certificate the server sent, add `-showcerts`:

```bash
openssl s_client -connect zemna.net:443 -servername zemna.net -showcerts </dev/null 2>/dev/null \
  | grep -E "^ [0-9] s:|^   i:"
```

```text
 0 s:CN=zemna.net
   i:C=US, O=Google Trust Services, CN=WE1
 1 s:C=US, O=Google Trust Services, CN=WE1
   i:C=US, O=Google Trust Services LLC, CN=GTS Root R4
 2 s:C=US, O=Google Trust Services LLC, CN=GTS Root R4
   i:C=BE, O=GlobalSign nv-sa, OU=Root CA, CN=GlobalSign Root CA
```

Now you can see three certificates. Note that my server sent the root as well: the issuer of the third one is `GlobalSign Root CA`, so it is a cross-signed copy, and I did not look into which path Chrome builds from it. You still cannot see the key types. You would run `openssl x509 -text` on each one by hand. That is where people stop. So I wrote a checker.

## A chain checker you can paste

This is `chain_check.py`, the actual file I ran. It uses only the `openssl` command and the Python standard library. It connects (or reads a saved PEM bundle), prints the key type of every certificate, and exits with code 1 when a CA certificate has a P-256 key, so you can drop it into a cron job or CI step.

```python {linenos=inline}
#!/usr/bin/env python3
"""List the key type of every certificate a server sends, and flag ECDSA P-256 CA keys.

Usage:
  python3 chain_check.py example.com            # connect on 443
  python3 chain_check.py example.com:8443
  python3 chain_check.py --pem chain.pem        # a saved PEM bundle
"""
import re
import subprocess
import sys

PEM = re.compile(r"-----BEGIN CERTIFICATE-----.+?-----END CERTIFICATE-----", re.S)


def fetch_chain(hostport):
    host, _, port = hostport.partition(":")
    port = port or "443"
    out = subprocess.run(
        ["openssl", "s_client", "-connect", f"{host}:{port}", "-servername", host, "-showcerts"],
        input="", capture_output=True, text=True, timeout=25,
    ).stdout
    return PEM.findall(out)


def describe(pem):
    text = subprocess.run(
        ["openssl", "x509", "-noout", "-subject", "-issuer", "-enddate", "-text"],
        input=pem, capture_output=True, text=True,
    ).stdout
    subject = re.search(r"subject=(.*)", text).group(1).strip()
    issuer = re.search(r"issuer=(.*)", text).group(1).strip()
    enddate = re.search(r"notAfter=(.*)", text).group(1).strip()
    algo = re.search(r"Public Key Algorithm: (\S+)", text).group(1)
    curve = re.search(r"ASN1 OID: (\S+)", text)
    bits = re.search(r"Public-Key: \((\d+) bit\)", text)
    is_ca = "CA:TRUE" in text
    if algo == "id-ecPublicKey" and curve:
        key = f"ECDSA {curve.group(1)}"
    else:
        key = f"{algo} {bits.group(1) if bits else '?'} bit"
    return {"subject": subject, "issuer": issuer, "end": enddate, "key": key, "is_ca": is_ca}


def main():
    if len(sys.argv) >= 3 and sys.argv[1] == "--pem":
        with open(sys.argv[2]) as fh:
            pems = PEM.findall(fh.read())
        label = sys.argv[2]
    elif len(sys.argv) == 2:
        pems = fetch_chain(sys.argv[1])
        label = sys.argv[1]
    else:
        print(__doc__)
        sys.exit(2)
    if not pems:
        print("no certificates received")
        sys.exit(1)
    print(f"chain for {label}: {len(pems)} certificate(s)")
    flagged = 0
    for i, pem in enumerate(pems):
        info = describe(pem)
        role = "CA  " if info["is_ca"] else "leaf"
        flag = ""
        if info["is_ca"] and info["key"] == "ECDSA prime256v1":
            flag = "  <-- P-256 CA key"
            flagged += 1
        print(f"[{i}] {role} {info['key']:<18} {info['subject']}  (expires {info['end']}){flag}")
    print("RESULT:", "P-256 CA key present" if flagged else "no P-256 CA key in the chain")
    sys.exit(1 if flagged else 0)


main()
```

Running it against my own site, this morning:

```text
$ python3 chain_check.py zemna.net
chain for zemna.net: 3 certificate(s)
[0] leaf ECDSA prime256v1   CN=zemna.net  (expires Jan 10 10:14:46 2027 GMT)
[1] CA   ECDSA prime256v1   C=US, O=Google Trust Services, CN=WE1  (expires Feb 20 14:00:00 2029 GMT)  <-- P-256 CA key
[2] CA   ECDSA secp384r1    C=US, O=Google Trust Services LLC, CN=GTS Root R4  (expires Jan 28 00:00:42 2028 GMT)
RESULT: P-256 CA key present
```

Read it from the bottom up. The root (`GTS Root R4`) uses a P-384 key, so it is not flagged. The intermediate that signed my leaf, `WE1`, uses a P-256 key, so it is. The leaf is P-256 too, but a leaf is not a CA, so the script does not flag it.

## Does the checker tell the truth? Two throwaway chains

A checker that I never tried on a known answer proves nothing. So I built two small chains with `openssl` on this machine: one whose CA key is P-256, one whose CA key is P-384. In both, the leaf key is P-256, so the only difference between them is the CA key. Nothing here touches a real CA or a real domain.

```bash
make_chain() {
  name="$1"; curve="$2"
  openssl genpkey -algorithm EC -pkeyopt ec_paramgen_curve:"$curve" -out "$name-ca.key"
  openssl req -x509 -new -key "$name-ca.key" -sha384 -days 30 -subj "/CN=Lab $name CA" \
    -addext "basicConstraints=critical,CA:TRUE" -out "$name-ca.pem"
  openssl genpkey -algorithm EC -pkeyopt ec_paramgen_curve:P-256 -out "$name-leaf.key"
  openssl req -new -key "$name-leaf.key" -subj "/CN=lab.example.test" -out "$name-leaf.csr"
  openssl x509 -req -in "$name-leaf.csr" -CA "$name-ca.pem" -CAkey "$name-ca.key" \
    -CAcreateserial -days 30 -sha384 -out "$name-leaf.pem"
  cat "$name-leaf.pem" "$name-ca.pem" > "$name-chain.pem"
}
make_chain p256 P-256
make_chain p384 P-384
```

Real output:

```text
=== chain A (CA key made with P-256) ===
chain for p256-chain.pem: 2 certificate(s)
[0] leaf ECDSA prime256v1   CN=lab.example.test  (expires Jan  6 01:02:46 2027 GMT)
[1] CA   ECDSA prime256v1   CN=Lab p256 CA  (expires Jan  6 01:02:46 2027 GMT)  <-- P-256 CA key
RESULT: P-256 CA key present
exit code: 1

=== chain B (CA key made with P-384) ===
chain for p384-chain.pem: 2 certificate(s)
[0] leaf ECDSA prime256v1   CN=lab.example.test  (expires Jan  6 01:02:46 2027 GMT)
[1] CA   ECDSA secp384r1    CN=Lab p384 CA  (expires Jan  6 01:02:46 2027 GMT)
RESULT: no P-256 CA key in the chain
```

Same leaf key, different verdict. That is the behavior I wanted: the script flags the CA key, not the leaf. It also shows the thing most blog posts skip: choosing P-384 for your own key does not change what sits above you.

## What this means for zemna.net, and what it does not

My site is served from Cloudflare Pages, and the leaf comes from Google Trust Services through an intermediate named WE1. I do not choose that chain, and I do not run a certificate job for this site. The leaf in front of me expires on Jan 10, 2027, before March 15, so its replacement has to be issued before the date. What I do not know is which intermediate will sign that replacement.

Here is what I can and cannot say:

- **Can say:** the chain my server sent this morning contains a P-256 CA key (WE1), and the announcement says to check "any certificate in their chain."
- **Cannot say:** whether Chrome counts an intermediate on its own, whether Google Trust Services will replace WE1, or whether visitors would see a warning on March 15. Chrome's text does not settle the first. I looked for a statement from the CA and my host about WE1 and found none, but that proves little; I only read the Google Trust Services front page and ran a web search.
- **Cannot test:** Chrome's behavior on a date that has not happened. I did not install a Chrome build, and no test I ran involved a browser.

So my plan is the plan the announcement gives: the party who can fix this is "your CA or hosting provider." For a managed host, that means watching their status page and asking one specific question. I put that question in the Monday list below.

One more observation, on a different point. The same `s_client` run negotiated the hybrid key exchange Google recommends (`Negotiated TLS1.3 group: X25519MLKEM768`). That is my client's OpenSSL 3.5.7 talking to the edge, and it concerns how keys are agreed, not which CA signed the certificate. Do not read it as a fix for the chain question.

## Two other CAs, two different answers

The same Chrome change lands very differently depending on who issued your certificate. Two public statements from last week show the range.

**Let's Encrypt** wrote on Dec 3 that its "ECDSA roots and intermediates use 384 bit keys." For end-entity certificates it currently supports both 256-bit and 384-bit ECDSA, depending on what the ACME client requests, and it recommends that ACME clients default to 384. By its own description, its ECDSA chain has no P-256 CA key. Its post also says it is aiming for Merkle Tree Certificates to be generally available in early February 2027, and adds that this timing depends on other parties.

**ZeroSSL** stated on a page last updated Dec 4 that every ZeroSSL certificate with an ECC key currently chains to an issuing CA with a P-256 key. It says it is migrating to new issuing CAs with P-384 keys, expected to be signed in the week of Dec 7, with issuance moving in the following week. Its stated conclusion: if that timeline holds, there is nothing to do before March 15, because 90-day certificates issued from the current CAs expire by then and renew onto the new chain. It also warns that setups which pin or hard-code intermediate certificates need updating.

Neither of those statements is mine, and I did not verify either CA's internals beyond reading the pages. They matter because they show why a single sentence of advice cannot be right for everyone:

![Timeline from Dec 7, 2026 to March 15, 2027, 98 days. Marks: ZeroSSL says new P-384 issuing CAs are expected to be signed in the week of Dec 7; my leaf expires Jan 10, 2027; Let's Encrypt aims for Merkle Tree Certificates in early February 2027; Chrome intends to stop trusting P-256 CA keys on March 15, 2027.](/img/chrome-p256-ca-keys-march-15-check-your-chain-2.png)

| Your situation | Who has to act | What to check |
|---|---|---|
| Managed host issues and renews for you | Your host, then you confirm | Run the checker after each renewal; ask the host which chain they will serve after March 15 |
| ACME client talking to a CA with a P-384 chain | Probably nobody | Run the checker once; note the CA's own statement |
| ACME client talking to a CA that says it still has P-256 CAs | The CA first, you on renewal | Read the CA's status page; renew after they announce the new chain |
| You pinned or copied an intermediate into config | You | Remove the pin; install the full chain delivered with the certificate |
| Internal services using a private CA | You, only if users reach them with Chrome | Run the checker. Chrome's post does not say whether private CAs are covered, and I did not verify it |

## Make it a standing check

One run on one day is a snapshot. A chain can change at renewal without anyone touching your repo. The cheap fix is to run the checker on a schedule against every public hostname you own and fail loudly on exit code 1.

```bash
#!/usr/bin/env bash
# chain-watch.sh -- run weekly. One hostname per line in hosts.txt.
status=0
while read -r host; do
  [ -z "$host" ] && continue
  if ! python3 chain_check.py "$host" > "out-$host.txt" 2>&1; then
    echo "P-256 CA key (or fetch error): $host"
    cat "out-$host.txt"
    status=1
  fi
done < hosts.txt
exit $status
```

Two limits to know before you trust it. The script exits 1 for a fetch failure as well as for a P-256 CA key, so read the message and not only the code. And it only checks port 443 on the names you list; a forgotten staging host, a webhook receiver on a custom port, or an internal admin panel will not appear unless you add it.

If you want a deployment-free version of the same discipline, my notes on [a green cron exit is not a finished job](/blog/a-green-cron-exit-is-not-a-finished-job/) cover why a script that "succeeds" without checking its output is worse than no script.

{{< field-note title="Field note" >}}
Certificate changes are the kind of work that lands on a Friday for the wrong person. A small team running a static site, a Laravel and Vue app and a couple of webhook endpoints usually has a different certificate story for each: one on a managed edge, one behind a load balancer with an ACME client, one with a vendor intermediate pasted into an Nginx file. A code review never shows the chain, because the chain is not in the diff. This post is a design argument plus a measurement of my own site, not a war story. When I inherit a service, I check three things before the application code: who renews the certificate, whether anything pins an intermediate, and which hostnames outside the main site speak TLS. If you manage several small services, as in the [AI agent operations notes](/ai-agent-operations/), keep the host list and the checker in one place so the answer to "which of ours chains to a P-256 CA" is a command, not a meeting.
{{< /field-note >}}

## What this post is not saying

- It is not saying P-256 is broken. ZeroSSL's page notes that no practical attack on P-256 or RSA-2048 has been publicly established, and Chrome's own post presents this as part of its post-quantum work and does not claim a break.
- It is not saying your site will show a warning. That depends on your CA's chain on March 15, which for most people is not decided yet.
- It is not saying a P-256 leaf is a problem for Chrome's trust rule. Google's separate advice to move server keys is a recommendation, and I did not change my own.
- It is not a Chrome test. I read documents and ran `openssl`; I never opened a browser against a distrusted chain.

## What you should do Monday morning

![Four steps: 1 list your public hostnames; 2 run chain_check.py on each; 3 for each flag, find out who renews it; 4 put a weekly run on a schedule.](/img/chrome-p256-ca-keys-march-15-check-your-chain-3.png)

1. **List your public hostnames.** Include the main site, the app, the API, the webhook endpoint, the admin panel and the marketing site on someone else's platform. Put them in `hosts.txt`, one per line.
2. **Run the checker on each one.** Save the output with the date. For each host, write one sentence: P-256 CA key present, or not.
3. **For every host that is flagged, find out who renews it.** Managed host, your ACME client, or a person. Then ask that party one specific question: "After March 15, 2027, will the certificate for this hostname chain to a CA that does not use an ECDSA P-256 key, and when will it change?" Keep the written answer.
4. **Look for pinned intermediates.** Search your Nginx, load balancer and app config for a certificate file you pasted by hand. Replace it with the full chain your CA delivers.
5. **Check your ACME client's default key type.** Let's Encrypt recommends that ACME clients default to 384-bit ECDSA or 3072-bit RSA for requested keys. If your client defaults to P-256, that is a decision to make on purpose, not a bug.
6. **Put `chain-watch.sh` on a weekly schedule,** and add one calendar note for February 2027 to run it manually before the date. If you have a [Laravel and Vue SaaS](/laravel-vue-saas/) with its own domain per customer, include those hostnames too.

Two earlier notes pair well with this list. [A Workers spending limit covers the whole account](/blog/cloudflare-workers-spending-limit-whole-account/) is another case where the owner of a setting is not who you assumed, and [24 Workers AI models passed their Nov 20 cutoff](/blog/workers-ai-retired-model-ids-grep-config/) is a one-grep deadline check you can run in the same session. The [developer tools notes](/developer-tools/) and [start here](/start-here/) collect the rest of the checklist habits.

## Further reading

{{< source href="https://blog.google/security/keeping-https-connections-safe-in-chrome/" label="Chrome Security Team: Keeping HTTPS Connections Safe in Chrome (Dec 3, 2026)" >}}

{{< source href="https://letsencrypt.org/2026/12/03/crypto-algorithms" label="Let's Encrypt: Cryptographic Algorithm Plans and Recommendations (Dec 3, 2026)" >}}

{{< source href="https://zerossl.com/p/ssl-in-late-2026" label="ZeroSSL: SSL & TLS in Late 2026, Chrome P-256 Distrust (status page, Dec 4-6, 2026)" >}}
