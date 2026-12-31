# Signing the Windows wallet (audit G-5)

The mainnet build workflow signs `hempcoin-qt.exe`, `hempcoind.exe` and `hempcoin-cli.exe` with Microsoft Artifact
Signing (formerly Trusted Signing) once the settings below exist. Until then the signing job is skipped and the
wallet is released unsigned, as before. The owner does every step himself: the account, the identity check and the
secrets are his, and nobody else should ever see the client secret.

## 1. Microsoft side (Azure portal, portal.azure.com)

1. Sign in, or create an Azure account with a pay as you go subscription. Artifact Signing is a paid monthly service
   and starts billing when the signing account is created.
2. In the subscription, open Resource providers and register **Microsoft.CodeSigning**.
3. Create an **Artifact Signing account** (Basic tier is enough). Note its name and its region. The region gives the
   endpoint, for example East US: `https://eus.codesigning.azure.net/`.
4. In the account, start **Identity validation**, type Public. Microsoft checks the name that will appear on the
   signature (a person or a company). This can take several business days.
5. When validation is done, create a **Certificate profile**, type Public Trust, linked to that validation. Note its
   name.
6. In Microsoft Entra ID, **App registrations**, create an app (for example "hempcoin-github-signing"), then under
   Certificates and secrets create a **client secret**. Note the tenant ID, the app's client ID and the secret value.
7. Back in the signing account, Access control (IAM): give that app the **Certificate Profile Signer** role.

## 2. GitHub side (the hempcoin repository, Settings)

Secrets and variables, Actions:

| Kind | Name | Value |
|---|---|---|
| Secret | `AZURE_TENANT_ID` | Directory (tenant) ID |
| Secret | `AZURE_CLIENT_ID` | The app's client ID |
| Secret | `AZURE_CLIENT_SECRET` | The client secret value |
| Variable | `AZURE_SIGNING_ENDPOINT` | For example `https://eus.codesigning.azure.net/` |
| Variable | `AZURE_SIGNING_ACCOUNT` | The signing account name |
| Variable | `AZURE_CERT_PROFILE` | The certificate profile name |

The next mainnet build then signs the programs, checks every signature on a real Windows machine, rebuilds
`SHA256SUMS.txt` inside the zip, and puts the signed zip in the draft release. If signing fails, no draft is made.

## Reproducible builds

A signature changes the file, so signed programs no longer match a rebuild byte for byte. The workflow keeps the
unsigned zip as the build artifact `unsigned-win64`; that zip is the one an outside rebuild should match.
