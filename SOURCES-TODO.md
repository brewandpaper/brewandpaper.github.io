# Sources that still need an exact address

`python build.py` writes this file from `content/guides/*.json`, so don't edit it by hand: change the source in its guide's file and build again.

The site doesn't launch until this list is empty. A test fails if `launched` is `true` in `site.json` while any source is still on it.

## Sources that say “search the site” (9)

Each needs the exact address of the page it names. Where one line names several pages, each page becomes a source of its own, with its own link and date.

| Guide | Source, as the page shows it | Links to now | Page needed |
| --- | --- | --- | --- |
| Getting your affairs in order (`/if-anything-happens-file/`) | NHS: advance decision to refuse treatment (search nhs.uk) | https://www.nhs.uk/ | Advance decision to refuse treatment |
| Getting your affairs in order (`/if-anything-happens-file/`) | Facebook Help Centre: legacy contacts (search “legacy contact”) | https://www.facebook.com/help/ | The Help Centre page about legacy contacts |
| Emergency binder (US) (`/us/emergency-binder/`) | National Institute on Aging: Getting Your Affairs in Order Checklist, and Advance Directives for Health Care (search nia.nih.gov) | https://www.nia.nih.gov/ | Getting Your Affairs in Order Checklist; Advance Care Planning: Advance Directives for Health Care |
| Emergency binder (US) (`/us/emergency-binder/`) | CFPB: what is a power of attorney, what is a revocable living trust, and does a person's debt go away when they die (search consumerfinance.gov) | https://www.consumerfinance.gov/ | What is a power of attorney (POA)?; What is a revocable living trust?; Does a person's debt go away when they die? |
| Emergency binder (US) (`/us/emergency-binder/`) | FINRA: plan now to smooth the transfer of your brokerage account assets on death (search finra.org) | https://www.finra.org/ | Plan Now to Smooth the Transfer of Your Brokerage Account Assets on Death |
| Emergency binder (US) (`/us/emergency-binder/`) | NAIC: Life Insurance Policy Locator (search content.naic.org) | https://content.naic.org/ | Learn How to Use the NAIC Life Insurance Policy Locator |
| Emergency binder (US) (`/us/emergency-binder/`) | VA National Cemetery Administration: pre-need burial eligibility (search cem.va.gov) | https://www.cem.va.gov/ | Pre-Need Burial Eligibility Determination |
| Emergency binder (US) (`/us/emergency-binder/`) | IRS: file the final income tax returns of a deceased person (search irs.gov) | https://www.irs.gov/ | File the final income tax returns of a deceased person |
| Emergency binder (US) (`/us/emergency-binder/`) | Facebook Help Center: legacy contacts (search “legacy contact”) | https://www.facebook.com/help/ | The Help Center page about legacy contacts |

## Sources that link to a site's home page (8)

Each needs either the exact page, or a yes that the home page is the right address because the site itself is the source. A confirmed one is marked `"home_page_is_source": true` in its guide's file and leaves this list.

| Guide | Source, as the page shows it | Links to now |
| --- | --- | --- |
| Getting your affairs in order (`/if-anything-happens-file/`) | NS&I: prize checker | https://www.nsandi.com/ |
| Getting your affairs in order (`/if-anything-happens-file/`) | FCA: Financial Services Register | https://register.fca.org.uk/ |
| Getting your affairs in order (`/if-anything-happens-file/`) | NHS Organ Donation | https://www.organdonation.nhs.uk/ |
| One list of everything you have (`/what-exists-register/`) | My Lost Account | https://www.mylostaccount.org.uk/ |
| One list of everything you have (`/what-exists-register/`) | NS&I: prize checker | https://www.nsandi.com/ |
| Moving home in later life (`/moving-in-later-life/`) | TV Licensing | https://www.tvlicensing.co.uk/ |
| Emergency binder (US) (`/us/emergency-binder/`) | Department of Labor: Retirement Savings Lost and Found | https://lostandfound.dol.gov/ |
| Emergency binder (US) (`/us/emergency-binder/`) | NAUPA: search for your unclaimed property | https://unclaimed.org/ |
