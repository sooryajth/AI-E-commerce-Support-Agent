# Demo Store Refund Policy

**Version:** demo-v1  
**Status:** Fictional policy for local demonstration only

## Request status

Only a delivered physical item within the 14-calendar-day return window can be considered, and only while refundable quantity remains. Eligible requests require explicit customer confirmation and are stored with status **REQUESTED**.

## Amount and payment

The simulated request amount is the item's recorded unit price multiplied by the confirmed quantity. Taxes, shipping, payment processing and money transfers are outside this demo. A request reference confirms record creation only; it does not mean funds were transferred.

## Fail-closed handling

Requests are not created if ownership, delivery, quantity, policy version or eligibility cannot be verified. Confirmation rechecks current eligibility in a database transaction.
