# Phase 5: AWS setup (one time, ~30 min, all free tier)

Region for everything: **Asia Pacific (Mumbai) `ap-south-1`**. Pick it in the
top-right of the console before each step.

## 1. Protect the account (5 min)
1. **MFA on root:** top-right account menu → *Security credentials* →
   *Assign MFA device* → Authenticator app (Google Authenticator / Authy).
2. **Zero-spend alert:** search *Budgets* → *Create budget* → *Use a template* →
   **Zero spend budget** → your email → Create.
   You get an email the moment anything costs even $0.01.
3. **Check your free tier:** search *Billing* → *Free Tier*. Note whether the
   account is on the 12-month free tier or the newer "Free plan" (credits, 6 months).

## 2. SSH key (on your laptop)
A key used only for this server. The private half never leaves your laptop.
```bash
ssh-keygen -t ed25519 -f ~/.ssh/secret-santa-backend -C secret-santa-backend   # set a passphrase when asked
cat ~/.ssh/secret-santa-backend.pub                                  # copy this line
```
EC2 → *Key pairs* → *Actions* → **Import key pair** → name `secret-santa-backend` → paste → Import.

## 3. Security group (the firewall)
EC2 → *Security groups* → *Create security group*:
- Name `secret-santa-backend`, description `Secret Santa website backend`, default VPC.
- Inbound rules:

| Type | Port | Source | Why |
|---|---|---|---|
| SSH | 22 | **My IP** | only your laptop can log in |
| HTTP | 80 | Anywhere-IPv4 | Let's Encrypt check + redirect to HTTPS |
| HTTPS | 443 | Anywhere-IPv4 | the app |

- Outbound: leave "All traffic".

Your home IP can change. If SSH suddenly times out: edit the SSH rule → Source → **My IP** → Save.

## 4. EC2 instance
EC2 → *Launch instance*:
- Name `secret-santa-backend-1`
- AMI: **Ubuntu Server 24.04 LTS** (64-bit x86, "Free tier eligible")
- Instance type: **t3.micro** ("Free tier eligible")
- Key pair: `secret-santa-backend`
- Network: *Select existing security group* → `secret-santa-backend`
- Storage: **20 GiB gp3** (free tier covers 30)
- *Advanced details* → **Metadata version: V2 only (token required)**
- Launch.

## 5. Fixed IP (Elastic IP)
EC2 → *Elastic IPs* → *Allocate* → Allocate → select it → *Actions* →
**Associate** → instance `secret-santa-backend-1` → Associate. Note the IP.
Free while attached to the running instance (within free tier hours).
If you ever delete the instance, release the IP too, or it bills.

## 6. Free domain (DuckDNS)
1. https://www.duckdns.org → sign in (GitHub).
2. Add a subdomain, e.g. `secretsanta-parth` → `secretsanta-parth.duckdns.org`.
3. Set its *current ip* to the Elastic IP → *update ip*.

## 7. Check it (on your laptop)
Add this to `~/.ssh/config` (replace the IP):
```
Host santa
    HostName <ELASTIC_IP>
    User ubuntu
    IdentityFile ~/.ssh/secret-santa-backend
    IdentitiesOnly yes
```
Then:
```bash
ssh santa 'uname -a && free -h'          # logs in with the key, shows ~1 GB RAM
dig +short secretsanta-parth.duckdns.org # prints the Elastic IP
ssh -o PubkeyAuthentication=no santa     # must FAIL: "Permission denied (publickey)"
```
The last line proves password login is off.

## Not needed yet (on purpose)
- **IAM role for the server:** only needed for S3 backups (Phase 7) or SQS mode.
- **IAM user / access keys:** deploys go over SSH, not the AWS API.
- **Load balancer (ALB):** costs money; nginx does the job until scaling stage 3.
