Take-Home Exercise — Enterprise Data Platform Access Slice
Data Leader, California Department of Health Care Services (DHCS)
Before you start
•	Time: 1 hour. We mean it. The limit is part of the exercise, not an obstacle to it.
•	Solo work. Show your work.
•	Use your AI coding tools. We expect it, and we want to see it. You will demo your AI environment during the interview and share your session transcript.
•	You will demonstrate three things: the build, a README, and your AI transcript.
Context
DHCS is building an enterprise data platform as shared infrastructure. Its consumers are not one audience:
•	State program staff. Some write SQL. Most do not.
•	County behavioral health departments, across a wide range of technical maturity.
•	External research and oversight partners.
•	Federal CMS reporting.
The data includes PHI and PII. The platform operates on zero-trust assumptions, has to satisfy the HIPAA minimum-necessary standard, and must clear a state security architecture review, a System Security Plan, and a SIMM 5310-C privacy assessment before it reaches production. Some of it is funded through an APD, which brings federal expectations with it.
It is expected to run for at least a decade. That is longer than any tool you would choose today will survive in its current form.
The task
Build a thin working slice of the consumer onboarding and access path.
A new consumer requests access to a dataset containing PHI. Show, end to end, how the platform decides what they get and provisions it — without a human in the loop.
The spine of the exercise. Cut what you need to; what you cut and why is part of what we will discuss:
1.	A dataset with a declared schema and a data classification marking which fields are PHI, PII or otherwise sensitive
2.	Two consumers with different entitlements — for example a county analyst limited to their own county with PHI masked, and a state program analyst with broader scope
3.	Access policy expressed as code or configuration, not prose
4.	Automated provisioning — access granted without a ticket
5.	An audit record of the decision
6.	One request granted and one request denied, both demonstrable
What is deliberately not required
Do not spend your hour on any of this. It earns you nothing:
•	Standing up cloud accounts, an identity provider, or a warehouse workspace you do not already have
•	UI polish, or a UI at all
•	Realistic data volume
•	Test coverage for its own sake
Local and in-memory is fine. Stub anything you would otherwise have to sign up for.
Synthetic data only. Do not use real PHI, real PII, or production data from any source, including a current or former employer.
Your stack
Any language or stack you like. If you already work in Databricks, Snowflake or similar and it is faster for you, use it — that is a first-class choice, not a bonus. If you do not, local and in-memory scores exactly the same. We are reading the design, not the platform.
What you will produce
1. The build. A repo or folder we can read, runnable on your machine.
2. A README, one page, with exactly these six headings and short answers:
•	What I built, and what I faked
•	What I deliberately cut, and why
•	Three decisions I would take to an architecture review
•	What breaks first when this becomes multi-tenant and real
•	Pre-mortem: the likeliest reason this platform is unusable in year three
•	One thing I am probably wrong about
3. Your AI transcript. Export the session or prompt log and have it available, unedited. There is no length limit and length is not scored. We read it to understand how you work with these tools, not to count anything.
We may ask for any of these before, during or after the interview. Have all three ready by the time we meet.
The interview
One hour, with the Director of Engineering and the Lead Enterprise Architect together.
•	You demo the build and your AI environment, roughly 10 minutes
•	We ask you to make a change live, in your own environment, roughly 12 minutes
•	We talk through execution, automation, and how you used AI
•	We talk through architecture, zero-trust, PHI handling, and the ten-year horizon
Have your environment ready to run and to edit. If it needs warm-up — a cluster or warehouse that takes minutes to start — start it before we begin.
How we will read this
We are not scoring polish, completeness, or how it looks. A rough slice with sharp reasoning beats a broad one without it.
What we are reading for is judgment, and judgment is visible in two places: the choices you made, and the ones you rejected. The most useful hour you can spend is to build something small, then ask yourself what is wrong with it — because that is the conversation we are going to have.
