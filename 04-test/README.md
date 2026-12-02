# API Automated Test Script

`test_api.py` in this folder is an interface-level automated test script for the HK Student Marketplace project. It verifies that the backend business logic, database read/write behaviour, permission isolation and item status transitions match the design.

The script is built on the Python `requests` library and calls the backend HTTP APIs directly. It does not open a browser or depend on the frontend pages, so it can run independently and is suitable for regression checks before each submission.

## Prerequisites

1. The backend service is running at `http://127.0.0.1:8000`.
2. The database has been initialised (schema script and base data already imported).
3. The Python environment has the `requests` library installed.

## Install Dependencies

```bash
pip install requests
```

## Run the Script

```bash
python tests/test_api.py
```

The script executes all test cases automatically in sequence. No manual interaction is required.

## Test Coverage

The test cases are organised by business module and cover the following areas.

**User module**

- Registration of new accounts (one seller, Buyer A and Buyer B)
- Login and maintenance of the login session

**Item module**

- Seller publishes an item
- Retrieve the item list
- Filter items by category
- Search items by keyword
- Retrieve item details

**Seller self-management**

- Delist an item
- Relist an item

**Message module**

- A buyer submits a message
- Message permission isolation: Buyer A can only see messages sent by itself and cannot see messages from Buyer B
- The seller can see all buyer messages under the item

**Reservation and transaction module**

- The seller reserves an item for a designated buyer
- After reservation, other buyers cannot search for the item and cannot access its detail page
- Delisting is blocked while the item is reserved (the reservation must be cancelled first)
- After cancelling the reservation, the item can be delisted normally
- Confirm sale, closing the transaction loop

## Output Format

Results are printed case by case in the following format:

```
✅ [PASS] Register user seller01
✅ [PASS] Seller publishes item
❌ [FAIL] Delist while reserved: blocked | expect: 400, actual: 200
```

- `PASS` means the actual result matches the expectation.
- `FAIL` means an assertion failed; both the expected and actual values are printed to help locate the problem.
- A completion notice is printed after all cases have run.

## Notes

- **Check the API routes first.** Routes in the script follow the conventional REST style (e.g. `/register`, `/login`, `/goods`). If your backend uses a common prefix such as `/api/`, concatenate `BASE_URL` with the actual path before running.
- **The script writes real data.** Accounts, items, messages and item status changes are all persisted to the database. When the same test account is registered again, the register endpoint may return "account already exists"; this is expected and the script treats that status as a pass.
- **Data independence.** Each run creates new item records and ends their lifecycle through reservation or sale, so existing records are not affected when judging correctness.
- **Troubleshooting order.** First confirm the backend service is running, then verify the API routes, and finally check whether the response field names (e.g. `id`, `sender`) match the values read by the script.

## File Description


| File          | Description                                                  |
| ------------- | ------------------------------------------------------------ |
| `test_api.py` | Automated API test script with all test cases and assertions |
| `README.md`   | This document                                                |

---

# Full Test Report: HK Student Marketplace 2.0

**Product testing and quality verification** — DSC5003 Group Project, Testing and Performance Evaluation Role


| Item                | Detail        |
| ------------------- | ------------- |
| Tested version      | 2.0           |
| Test execution date | November 2026 |
| Document status     | Final         |

## 1  Test Overview

### 1.1  Objectives

This test was conducted against version 2.0 of the HK Student Marketplace second-hand trading platform, in a locally deployed, fully integrated front-end and back-end environment. The testing focused on the correctness of the platform transaction main flow, that is, the complete sequence from item publication, buyer enquiry and seller self-management of item status, through item reservation, to confirmation of sale or cancellation of the reservation. The purpose was to confirm that each module behaves as designed and to verify the effectiveness of the fixes applied in version 2.0 to defects inherited from version 1.0.

It should be noted that this test is a quality assessment of a functional verification and process confirmation nature. It does not target stress testing or security penetration testing. The transaction main flow involves multiple status transitions and cross-role permissions, and is therefore the area where defects concentrate; it was accordingly designated the primary object of this test.

### 1.2  Scope

The scope covers the following five modules, comprising 26 test cases in total:

1. User module: registration, login and access control for unauthenticated users;
2. Item browsing and publication module: item list, keyword search, category filtering, item publication and item details;
3. Seller self-management module: item delisting (Delist) and relisting (Relist);
4. Message enquiry module: message submission, content validation, message visibility and data persistence;
5. Transaction flow module: item reservation (Reserve), confirmation of sale (Confirm Sale) and cancellation of reservation (Cancel Reservation).

Out of scope: payment and settlement, instant chat, item image upload and layout rendering, and mobile adaptation. These functions are not part of the version 2.0 delivery scope and therefore do not serve as criteria for the quality judgement in this round.

### 1.3  Test Environment

Testing was carried out in a local development environment with the front-end and back-end services running concurrently, using the simulated dataset initialised by the project. The environment configuration is shown in Table 1.

**Table 1  Test environment configuration**


| Item              | Configuration                                                                                                  |
| ----------------- | -------------------------------------------------------------------------------------------------------------- |
| Deployment        | Local development environment, front-end and back-end deployed separately                                      |
| Front-end service | Static file service at`http://127.0.0.1:8080`                                                                  |
| Back-end service  | Flask application at`http://127.0.0.1:5001`                                                                    |
| Database          | MySQL, database name`hk_secondhand`, character set utf8mb4                                                     |
| Test dataset      | 100 users, 300 items, 250 messages                                                                             |
| Test tools        | Browser F12 developer tools (Network / Console), API smoke test script`smoke_check.py`, phpMyAdmin SQL console |
| Test accounts     | One seller and one buyer; an incognito window used to simulate unauthenticated and third-user scenarios        |

### 1.4  Test Methods

Three complementary methods were used so that conclusions would not rest on interface appearance alone.

1. Manual end-to-end testing. Business processes were executed in the browser following real user paths. At each step the page behaviour, the request status code and response body in the Network panel, and the database records were observed simultaneously to confirm that the three layers agreed.
2. API smoke testing. `smoke_check.py` was run against the core endpoints for registration, login, item list, messages and item publication, confirming that all returned 200 or 201 status codes and that invalid requests returned the agreed error codes and messages.
3. Status transition verification. For the transaction flow, operations were performed in parallel in two independent browser sessions as seller and buyer, verifying whether status changes synchronise in both directions, persist, and are reversible.

### 1.5  Summary of Results

All 26 test cases were executed: 25 passed, and 1 concerns a defect inherited from version 1.0 that was confirmed fixed in version 2.0 (see Chapter 5). The core transaction flow is functionally complete, the status transition logic is self-consistent, and permission isolation is effective. No high-severity defect blocking a business process was found. The modules under test meet the delivery standard for the current version.

## 2  Business Model of the System under Test

This chapter first defines the item states and permission rules, which serve as the basis for designing the subsequent test cases. The expected results of every test case are derived directly from this model rather than from interface screenshots or subjective impressions.

### 2.1  Item State Machine

An item on the platform has three states and four transition paths between them. The sold state is terminal and cannot return to a sellable state. State definitions and transition conditions are shown in Table 2.

**Table 2  Item state definitions and transition rules**


| State       | Meaning  | Entry condition                                            | Permitted operations                          | Storefront visibility               |
| ----------- | -------- | ---------------------------------------------------------- | --------------------------------------------- | ----------------------------------- |
| `available` | On sale  | Seller publishes the item, or the reservation is cancelled | Delist, Reserve (seller designates the buyer) | Visible and searchable to all users |
| `reserved`  | Reserved | Seller reserves the item for a designated buyer            | Cancel Reservation, Confirm Sale              | Hidden from all external buyers     |
| `sold`      | Sold     | Seller confirms the sale                                   | None (terminal state)                         | Hidden from all external buyers     |

Two constraints follow directly from the state machine: an item in the reserved state cannot be delisted directly, and the reservation must first be cancelled to return it to available; sold is a terminal state in which neither the delist nor the relist button is rendered. These two constraints correspond to test cases G-05 and T-04 respectively.

### 2.2  Permission and Visibility Rules

The platform involves two kinds of subjects, buyers and sellers. Permission is not a simple matter of being logged in or not, but is subdivided by role and by item ownership. The rules are shown in Table 3.

**Table 3  Role permissions and data visibility rules**


| Action                                    | Unauthenticated                 | Buyer                                            | Seller (owner)              | Other buyers                 |
| ----------------------------------------- | ------------------------------- | ------------------------------------------------ | --------------------------- | ---------------------------- |
| Browse and search items                   | Permitted                       | Permitted                                        | Permitted                   | Permitted                    |
| Publish an item                           | Entry not rendered; API rejects | Permitted                                        | Permitted                   | Permitted                    |
| View message content                      | Not permitted                   | Only own messages                                | All messages of the item    | Cannot see others' messages  |
| Submit a message                          | Entry not rendered; API rejects | Permitted                                        | Not permitted               | Permitted                    |
| Delist / relist                           | Not permitted                   | Not permitted                                    | Permitted (available state) | Not permitted                |
| Reserve, confirm sale, cancel reservation | Not permitted                   | Not permitted                                    | Permitted (reserved state)  | Not permitted                |
| Access reserved / sold items              | Not searchable or accessible    | Reserved buyer can access the transaction record | Permitted                   | Not searchable or accessible |

## 3  Test Cases and Execution Results

### 3.1  User Module

The user module is the precondition for all business activities. Testing focused on registration validation, login authentication and control of functional entry points in the unauthenticated state.

**Table 4  User module test cases and results**


| ID   | Test item                                         | Expected result                                                                               | Actual result                                                                | Verdict |
| ---- | ------------------------------------------------- | --------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------- | ------- |
| U-01 | Normal registration (valid username and password) | Registration succeeds, a record is added to the`users` table, the page redirects to login     | 201 returned, record added, login works                                      | Pass    |
| U-02 | Registration with a duplicate username            | Request intercepted with a message that the username or email already exists; no record added | Message shown that the username or email already exists; no data written     | Pass    |
| U-03 | Registration with an empty username               | Front-end or back-end validation blocks submission; nothing written to the database           | Front-end message that this field is required; request not sent              | Pass    |
| U-04 | Login with correct credentials                    | Login succeeds and a session is established                                                   | 200 returned, session maintained, item home page reached                     | Pass    |
| U-05 | Login with a wrong password                       | Login fails, no session established                                                           | Message shown that the username or password is incorrect; no session granted | Pass    |
| U-06 | Unauthenticated access to My Listings             | Access blocked or the entry hidden                                                            | The My Listings section is not rendered when unauthenticated                 | Pass    |

### 3.2  Item Browsing and Publication Module

This module verifies the complete display of item information and the write path of publication. The focus is the control of the publication entry point in the unauthenticated state, together with the accuracy of search and filter results.

**Table 5  Item browsing and publication module test cases and results**


| ID   | Test item                                    | Expected result                                                                  | Actual result                                                       | Verdict |
| ---- | -------------------------------------------- | -------------------------------------------------------------------------------- | ------------------------------------------------------------------- | ------- |
| G-01 | Browse the complete item list                | All items returned, with title, price, category and image rendered correctly     | 200 returned; all 300 items rendered completely                     | Pass    |
| G-02 | Keyword search                               | Matching results returned; an empty list is indicated when nothing matches       | Results match the keyword; empty results are prompted               | Pass    |
| G-03 | Filter by category                           | The list shows only items of the selected category                               | Filtered results match the category                                 | Pass    |
| G-04 | Publish an item while logged in              | A record is added to the`goods` table and the new item appears in the list       | 201 returned, the new item is displayed                             | Pass    |
| G-05 | Attempt to publish while unauthenticated     | The publication entry is hidden and the API rejects the request                  | Publish button not rendered; direct API call returns unauthorised   | Pass    |
| G-06 | View item details                            | Title, price, description, seller information and the message area are displayed | Information complete; the message area follows the visibility rules | Pass    |
| G-07 | Attempt to modify another user's item status | Authorisation blocks the operation; other users' data unchanged                  | API rejects the request; only own items can be operated on          | Pass    |

### 3.3  Seller Self-Management (Delist / Relist) Module

This module is a capability newly added in version 2.0 and replaces the constrained design of version 1.0, in which an item status could only be changed after a buyer had left a message. Testing confirmed the seller's ability to control available items independently, and the retention of message data after an item is delisted.

**Table 6  Seller self-management module test cases and results**


| ID   | Test item                                   | Expected result                                                      | Actual result                                                 | Verdict |
| ---- | ------------------------------------------- | -------------------------------------------------------------------- | ------------------------------------------------------------- | ------- |
| S-01 | Delist an available item                    | Status changes and the item disappears from the storefront           | Status updated; the item no longer appears in the storefront  | Pass    |
| S-02 | Relist a delisted item                      | Status returns to available and the item reappears in the storefront | Status restored; the item is visible again                    | Pass    |
| S-03 | Delist and relist an item that has messages | Operations succeed and historical messages are retained              | Status switches correctly; message records fully retained     | Pass    |
| S-04 | Delist an item without any message          | Operation succeeds (the version 1.0 defect is fixed in 2.0)          | Delisting works without messages; the button renders normally | Pass    |

A note on invalid-operation scenarios: the system renders operation buttons dynamically according to the item state, and no corresponding entry exists in inapplicable states. Repeated delisting, repeated relisting and delisting or relisting a sold item therefore have no trigger path in the interface and do not constitute separate test cases. Protection for such scenarios is implemented at two levels, the button rendering logic and the back-end state machine validation; their API-level behaviour is covered by S-02 and T-04.

### 3.4  Message Enquiry Module

The message module involves three dimensions at once: content validation, data persistence and permission isolation. Testing was divided into two groups: the first half verifies the correctness of submission and storage, and the second half verifies the visibility rules.

**Table 7  Message enquiry module test cases and results**


| ID   | Test item                                      | Expected result                                                                  | Actual result                                                       | Verdict |
| ---- | ---------------------------------------------- | -------------------------------------------------------------------------------- | ------------------------------------------------------------------- | ------- |
| M-01 | Submit a message in mixed Chinese and English  | Submission succeeds and the seller can view it                                   | Message written successfully; visible to the seller                 | Pass    |
| M-02 | Submit a long message                          | Stored and displayed normally, without truncation or error                       | Long text displayed in full                                         | Pass    |
| M-03 | Submit a message containing special characters | Stored and rendered normally, without garbled text or page errors                | Special characters escaped and displayed correctly                  | Pass    |
| M-04 | Submit empty content                           | Front-end or back-end validation blocks it; no record created                    | Message that this field is required; no message created             | Pass    |
| M-05 | Multiple messages from the same buyer          | Displayed in chronological order without overwriting each other                  | Multiple messages listed in order                                   | Pass    |
| M-06 | Messages from different buyers                 | The seller can distinguish enquirers, each shown separately                      | Separated into distinct conversations by buyer                      | Pass    |
| M-07 | A buyer viewing another buyer's messages       | Not visible; only own messages can be viewed                                     | Buyer conversations isolated; other users' content cannot be viewed | Pass    |
| M-08 | Submit a message while unauthenticated         | Entry hidden and the API rejects the request                                     | Message box not rendered; API returns unauthorised                  | Pass    |
| M-09 | Message data after refreshing the page         | Data persisted and not lost                                                      | Message records complete after refresh                              | Pass    |
| M-10 | Messages retained after the item is delisted   | Historical enquiry records retained; only the item is hidden from the storefront | Messages of the delisted item remain visible to the seller          | Pass    |

### 3.5  Item Reservation Module

Reservation is the intermediate state of the transaction flow and involves three behaviours at once: designation of a specific buyer, global hiding and status locking. It is the most constraint-intensive stage of the whole process.

**Table 8  Item reservation module test cases and results**


| ID   | Test item                                      | Expected result                                                                                                | Actual result                                                                             | Verdict |
| ---- | ---------------------------------------------- | -------------------------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------- | ------- |
| R-01 | Seller reserves an item for a designated buyer | Status changes from`available` to `reserved` and a transaction record is generated                             | Status updated; a record appears in My Transactions                                       | Pass    |
| R-02 | Accuracy of the designated reservation target  | The reservation is bound to the designated buyer, not to an arbitrary buyer                                    | The buyer identity in the transaction record is correct                                   | Pass    |
| R-03 | External visibility of a reserved item         | Hidden across the site; other buyers cannot search or access it, including buyers who previously left messages | Search returns no result; the detail page is unreachable by direct access                 | Pass    |
| R-04 | The buyer's view of the reservation            | The corresponding record appears in My Transactions with correct item information                              | Record displayed normally; item information correct                                       | Pass    |
| R-05 | Attempting to delist while reserved            | Rejected; the reservation must be cancelled first                                                              | The system prompts that the reservation must be cancelled first; delisting cannot proceed | Pass    |
| R-06 | Buyer and seller refreshing after reservation  | Status and record persisted and consistent on both sides                                                       | Status consistent on both sides; no data lost                                             | Pass    |

### 3.6  Confirmation of Sale and Cancellation of Reservation

This module covers the two terminal branches of the transaction flow: confirming the sale, which enters the terminal `sold` state, or cancelling the reservation, which returns the item to `available`. Testing also verified the irreversibility of the final state and the repeatability of the process.

**Table 9  Confirmation of sale and cancellation of reservation test cases and results**


| ID   | Test item                                               | Expected result                                                                    | Actual result                                                              | Verdict |
| ---- | ------------------------------------------------------- | ---------------------------------------------------------------------------------- | -------------------------------------------------------------------------- | ------- |
| T-01 | Seller performs Confirm Sale                            | Status becomes`sold` and the transaction record becomes `completed`                | Status and record updated together; the item is hidden from the storefront | Pass    |
| T-02 | Both parties view the transaction record after the sale | Both sides show a`completed` record                                                | Records consistent for buyer and seller                                    | Pass    |
| T-03 | Reservation buttons after the sale                      | Cancel Reservation and Confirm Sale disappear                                      | Buttons no longer rendered                                                 | Pass    |
| T-04 | Delist and relist operations in the sold state          | No Delist / Relist entry; the API rejects the request                              | Buttons not rendered; no valid API path exists                             | Pass    |
| T-05 | Both parties refreshing after the sale                  | `sold` and `completed` persisted and consistent                                    | Status fully retained after refresh                                        | Pass    |
| T-06 | Seller cancels the reservation                          | Returns to`available`, visible in the storefront again, reservation record cleared | Status restored; the transaction record removed                            | Pass    |
| T-07 | Re-running the process after cancelling                 | Messages and reservation can be repeated with no residual lock                     | The complete process can be executed again                                 | Pass    |

## 4  Confirmation of Key Product Behaviours

In addition to the individual test cases, three product behaviours spanning multiple modules were confirmed during testing. These are not interface details but design constraints that directly determine the scope of information exposure and data consistency on the platform, and must be retained as regression priorities in future iterations.

### 4.1  Message Conversation Isolation

Buyers cannot view each other's messages. On the item detail page each buyer sees only its own exchange with the seller, while the seller sees all buyer messages under the item, separated into independent conversations per buyer. This rule serves both privacy protection and transaction facilitation: it prevents buyers from observing each other's negotiating positions, and it allows the seller to communicate in parallel with several potential buyers without mixing up the threads. Covered by test cases M-07 and M-05.

### 4.2  Global Hiding of Items Not On Sale

Once an item enters the `reserved` or `sold` state it is hidden from all external buyers: the search endpoint does not return it, and its detail page cannot be reached even by direct access. The rule also applies to buyers who left messages earlier — after an item is reserved for Buyer A, Buyer B, who previously enquired about it, can no longer search for or open it. The design guarantees the exclusivity of the reservation and prevents the item from being further enquired about or mistakenly ordered while it is locked. Covered by test case R-03.

### 4.3  Operation Control Driven by Entry State

Whether an operation button is rendered is determined jointly by the current item state and the current user role; no corresponding entry exists in inapplicable scenarios, and the back end simultaneously performs state machine validation and authorisation. The effect of this two-level control is that invalid operations cannot be triggered at the interface level, and even if the front end is bypassed and the API is called directly, the request is rejected by the back-end state machine validation. In testing, scenarios such as operating on another user's item from a different account and delisting directly while reserved were effectively blocked in this way. Covered by test cases G-07 and R-05.

## 5  Defect Records and Fix Status

Two defects were recorded in this round of testing, both inherited from version 1.0 and both confirmed closed in version 2.0. No new defect was found in version 2.0.

**Table 10  Defect records**


| ID      | Module                 | Description                                                                                                                                                                                    | Severity | Status       | Verification                                                                                        |
| ------- | ---------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | -------- | ------------ | --------------------------------------------------------------------------------------------------- |
| BUG-001 | Seller item management | In version 1.0 a seller could change the status of an item only after receiving a buyer's message; with no messages the item could not be operated on at all                                   | Medium   | Fixed in 2.0 | Version 2.0 supports delisting and relisting without messages; see S-04                             |
| BUG-002 | Seller item management | In version 1.0 the back end already implemented self-service delisting and relisting, but the front end had not been connected to the corresponding endpoints, so the function was unavailable | Medium   | Fixed in 2.0 | Front end and back end are now connected and the full delist / relist flow works; see S-01 and S-02 |

Severity criteria: high means the core business process is blocked and the system is unusable; medium means the function is available but behaves illogically or a permission boundary fails; low means an interface display blemish that does not affect business logic. Although BUG-001 did not crash the system, it prevented a seller from withdrawing an item after publishing it, effectively blocking the closed loop of item management, and was therefore rated medium.

One non-business issue was also recorded: a 404 request for `favicon.ico` in the browser console. This resource is a default browser icon request and affects neither business functions nor page rendering; it is recorded as a low-severity issue and excluded from the defect fix list.

## 6  Conclusions and Recommendations

### 6.1  Conclusions

Version 2.0 completes the fixes for the defects inherited from version 1.0, adds seller self-service delisting and relisting, and on that basis forms a complete transaction flow: publish an item, buyer enquiry by message, seller management of item status, reservation for a designated buyer, and either confirmation of sale or cancellation of the reservation with a return to sale. Of the 26 test cases, 25 passed, and the single defect case is confirmed as fixed in Chapter 5.

In terms of quality, functional completeness, status transition consistency and permission isolation all meet the design requirements. No data corruption or unauthorised access occurred in multi-role cross scenarios, and status remained consistent after page refreshes and operations performed from both sides, which indicates that state persistence and synchronisation are reliably implemented. The modules under test satisfy the delivery standard for the current version.

### 6.2  Recommendations

1. Regression priorities. The item state machine and the entry rendering logic are the core constraints confirmed in this round. Any later change involving the transaction flow, the item list endpoint or permission middleware should regress R-03, R-05 and T-04 to prevent the implicit rules from being broken unintentionally.
2. Test surface still to be covered. This round focused on the transaction main flow. Field validation in the item publication form (negative price, over-long description, invalid category), image upload, and boundary value combinations for search and filtering have not been covered and should be added to the regression set in the next version.
3. Non-functional testing. The system runs normally at the current data scale of 300 items and 250 messages, but response behaviour under concurrent reservations and large item volumes has not been verified, nor has any API-level security testing been performed. A round of basic load verification is recommended before delivery.
4. Deployment form. The current environment uses the Flask built-in development server, which is suitable only for local verification. For actual delivery it should be replaced with a production WSGI server behind a reverse proxy.

## Appendix  Test Data and Environment Records

**Table 11  Size of the test dataset**


| Data object    | Table     | Records | Purpose                                                           |
| -------------- | --------- | ------- | ----------------------------------------------------------------- |
| Platform users | `user`    | 100     | Registration, login and multi-role permission verification        |
| Items          | `item`    | 300     | List browsing, search, filtering and status transitions           |
| Item messages  | `message` | 250     | Conversation isolation, persistence and retention after delisting |

API smoke test results: the core endpoints for registration (201), login (200), item list (200), item details (200), message submission (200) and item publication (201) all returned normal status codes, while invalid inputs returned the agreed error codes and messages. No blocking issue was found at the API level.
