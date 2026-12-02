const get = id => document.getElementById(id);
const grid = get("itemsGrid");
const results = get("resultCount");
const more = get("more");
const modal = get("detailsModal");
const filters = {
    keyword: get("searchInput"),
    category_id: get("category"),
    min_price: get("min-price"),
    max_price: get("max-price")
};

async function api(path, options) {
    const response = await fetch(path, options);
    const result = await response.json();
    if (!response.ok || !result.success) {
        throw new Error(result.error?.message || result.message || "Request failed.");
    }
    return result;
}

let page = 1;
let requestNumber = 0;
let activeQuery = "";

function makeCard(item) {
    const card = document.createElement("div");
    card.className = "item-card";
    const title = document.createElement("h3");
    title.textContent = item.title;
    const price = document.createElement("p");
    price.textContent = "Price: HK$" + item.price;
    const condition = document.createElement("p");
    condition.textContent = "Condition: " + item.item_condition;
    const button = document.createElement("button");
    button.className = "details-button";
    button.type = "button";
    button.textContent = "View Details";
    button.addEventListener("click", () => showDetails(item.item_id, button));
    card.append(title, price, condition, button);
    return card;
}

async function loadItems(reset = true) {
    const request = ++requestNumber;
    if (reset) {
        page = 1;
        const query = new URLSearchParams();
        for (const [key, control] of Object.entries(filters)) {
            if (control.value.trim()) query.set(key, control.value.trim());
        }
        activeQuery = query.toString();
        grid.replaceChildren();
    }
    const query = new URLSearchParams(activeQuery);
    query.set("page", page);
    more.disabled = true;
    results.textContent = "Loading items…";
    try {
        const result = await api("/api/items?" + query);
        if (request !== requestNumber) return;
        grid.append(...result.data.map(makeCard));
        results.textContent = `Showing ${grid.childElementCount} of ${result.meta.total} items`;
        more.hidden = page >= result.meta.total_pages;
        page++;
    } catch (error) {
        if (request !== requestNumber) return;
        results.textContent = error.message;
        more.hidden = reset;
    } finally {
        if (request === requestNumber) more.disabled = false;
    }
}

async function showDetails(id, trigger) {
    trigger.disabled = true;
    try {
        const {data: item} = await api("/api/items/" + id);
        const fields = {
            Title: item.title, Category: item.category_name, Price: item.price,
            Condition: item.item_condition, Status: item.status,
            Description: item.description || ""
        };
        for (const [name, value] of Object.entries(fields)) {
            get("modal" + name).textContent = value;
        }
        modal.classList.add("show");
        modal.setAttribute("aria-hidden", "false");
        get("closeModal").focus();
        modal.returnFocus = trigger;
        openInquiries(item);
    } catch (error) {
        results.textContent = error.message;
    } finally {
        trigger.disabled = false;
    }
}

function closeModal() {
    if (!modal.classList.contains("show")) return;
    modal.classList.remove("show");
    modal.setAttribute("aria-hidden", "true");
    closeInquiries();
    modal.returnFocus?.focus();
}

get("closeModal").addEventListener("click", closeModal);
modal.addEventListener("click", event => { if (event.target === modal) closeModal(); });
document.addEventListener("keydown", event => { if (event.key === "Escape") closeModal(); });
get("searchButton").addEventListener("click", () => loadItems());
get("filterButton").addEventListener("click", () => loadItems());
filters.keyword.addEventListener("keydown", event => { if (event.key === "Enter") loadItems(); });
get("resetButton").addEventListener("click", () => {
    for (const control of Object.values(filters)) control.value = "";
    loadItems();
});
more.addEventListener("click", () => loadItems(false));

filters.category_id.replaceChildren(new Option("All Categories", ""));
api("/api/options").then(({data}) => {
    for (const category of data.categories) {
        filters.category_id.add(new Option(category.category_name, category.category_id));
        get("publishForm").elements.category_id.add(new Option(category.category_name, category.category_id));
    }
}).catch(error => {
    filters.category_id.disabled = true;
    filters.category_id.options[0].text = "Categories unavailable";
    console.error(error);
});
loadItems();


const authForm = get("authForm");
const publishForm = get("publishForm");
let registering = false;

function post(path, data, method = "POST") {
    return api(path, {
        method,
        headers: {"Content-Type": "application/json"},
        body: JSON.stringify(data)
    });
}

function showAccount(user) {
    setActivityUser(user);
    authForm.hidden = Boolean(user);
    get("logout").hidden = !user;
    get("publishSection").hidden = !user;
    get("accountName").textContent = user ? (user.nickname || user.username) : "";
    get("publishFeedback").textContent = user ? "" : "Log in to publish an item.";
}

get("authMode").addEventListener("click", () => {
    registering = !registering;
    get("emailField").hidden = !registering;
    authForm.elements.email.required = registering;
    authForm.elements.password.minLength = registering ? 8 : 1;
    authForm.elements.password.autocomplete = registering ? "new-password" : "current-password";
    get("authSubmit").textContent = registering ? "Register" : "Log in";
    get("authMode").textContent = registering ? "Back to log in" : "Create an account";
    get("authFeedback").textContent = "";
});

authForm.addEventListener("submit", async event => {
    event.preventDefault();
    const fields = new FormData(authForm);
    const credentials = {username: fields.get("username"), password: fields.get("password")};
    get("authSubmit").disabled = true;
    get("authMode").disabled = true;
    try {
        if (registering) {
            await post("/api/auth/register", {...credentials, email: fields.get("email")});
            registering = false;
            get("emailField").hidden = true;
            authForm.elements.email.required = false;
            authForm.elements.password.minLength = 1;
            authForm.elements.password.autocomplete = "current-password";
            get("authSubmit").textContent = "Log in";
            get("authMode").textContent = "Create an account";
            get("authFeedback").textContent = "Account created. You can now log in.";
        } else {
            const {data} = await post("/api/auth/login", credentials);
            authForm.reset();
            showAccount(data);
            get("authFeedback").textContent = "Logged in.";
        }
    } catch (error) {
        get("authFeedback").textContent = error.message;
    } finally {
        authForm.elements.password.value = "";
        get("authSubmit").disabled = false;
        get("authMode").disabled = false;
    }
});

get("logout").addEventListener("click", async event => {
    const button = event.currentTarget;
    button.disabled = true;
    try {
        await post("/api/auth/logout", {});
        showAccount(null);
        get("authFeedback").textContent = "Logged out.";
    } catch (error) {
        get("authFeedback").textContent = error.message;
    } finally {
        button.disabled = false;
    }
});

publishForm.addEventListener("submit", async event => {
    event.preventDefault();
    const button = event.submitter;
    button.disabled = true;
    const fields = Object.fromEntries(new FormData(publishForm));
    try {
        await post("/api/items", {...fields, category_id: Number(fields.category_id)});
        publishForm.reset();
        for (const control of Object.values(filters)) control.value = "";
        get("publishFeedback").textContent = "Item published.";
        await Promise.all([loadItems(), reloadActivity()]);
    } catch (error) {
        get("publishFeedback").textContent = error.message;
    } finally {
        button.disabled = false;
    }
});

api("/api/auth/me").then(({data}) => showAccount(data)).catch(() => showAccount(null));



let activityUser = null;
let inquiryItem = null;
let messagePage = 1;
let inquiryVersion = 0;
const inquiryForm = get("inquiryForm");
const buyerSelect = get("inquiryBuyer");

function actionButton(label, action) {
    const button = document.createElement("button");
    button.type = "button";
    button.textContent = label;
    button.addEventListener("click", action);
    return button;
}

function setActivityUser(user) {
    activityUser = user;
    get("activity").hidden = !user;
    if (user) reloadActivity();
    else {
        closeDetailsModalForAccount();
        get("myListings").replaceChildren();
        get("myTransactions").replaceChildren();
    }
}

function closeDetailsModalForAccount() {
    if (modal.classList.contains("show")) closeModal();
}

function closeInquiries() {
    inquiryVersion++;
    inquiryItem = null;
    get("inquiries").hidden = true;
    inquiryForm.hidden = true;
    get("messageList").replaceChildren();
    buyerSelect.replaceChildren();
    inquiryForm.reset();
}

function openInquiries(item) {
    closeInquiries();
    if (!activityUser) return;
    inquiryItem = item;
    messagePage = 1;
    get("inquiries").hidden = false;
    get("moreMessages").hidden = true;
    get("inquiryFeedback").textContent = "";
    loadMessages();
}

async function loadMessages() {
    if (!inquiryItem || !activityUser) return;
    const version = inquiryVersion;
    const seller = inquiryItem.seller_id === activityUser.user_id;
    const active = ["available", "reserved"].includes(inquiryItem.status);
    const moreButton = get("moreMessages");
    moreButton.disabled = true;
    try {
        const {data} = await api("/api/items/" + inquiryItem.item_id + "/messages?page=" + messagePage);
        if (version !== inquiryVersion) return;
        for (const message of data) {
            const row = document.createElement("li");
            row.textContent = (message.sender_name || "User #" + message.sender_id) + ": " + message.content;
            get("messageList").append(row);
            if (seller && message.receiver_id === activityUser.user_id &&
                !Array.from(buyerSelect.options).some(option => Number(option.value) === message.sender_id)) {
                buyerSelect.add(new Option((message.sender_name || "Buyer") + " (#" + message.sender_id + ")", message.sender_id));
            }
        }
        moreButton.hidden = data.length < 20;
        messagePage++;
        get("buyerField").hidden = !seller;
        inquiryForm.hidden = !active || (seller && !buyerSelect.options.length);
        get("reserveBuyer").hidden = !seller || inquiryItem.status !== "available";
        if (seller && active && !buyerSelect.options.length) {
            get("inquiryFeedback").textContent = "Buyers who inquire will appear here.";
        }
    } catch (error) {
        if (version === inquiryVersion) get("inquiryFeedback").textContent = error.message;
    } finally {
        if (version === inquiryVersion) moreButton.disabled = false;
    }
}

async function sendInquiry(event) {
    event.preventDefault();
    const item = inquiryItem;
    if (!item || !activityUser) return;
    const payload = {content: inquiryForm.elements.content.value};
    if (item.seller_id === activityUser.user_id) payload.receiver_id = Number(buyerSelect.value);
    const button = event.submitter;
    button.disabled = true;
    try {
        await post("/api/items/" + item.item_id + "/messages", payload);
        if (inquiryItem === item) openInquiries(item);
    } catch (error) {
        if (inquiryItem === item) get("inquiryFeedback").textContent = error.message;
    } finally {
        button.disabled = false;
    }
}

const activityLists = [
    {path: "/api/me/items", list: get("myListings"), more: get("moreListings"), page: 1},
    {path: "/api/me/transactions", list: get("myTransactions"), more: get("moreTransactions"), page: 1}
];
let activityVersion = 0;

function activityRow(record) {
    const row = document.createElement("li");
    const label = document.createElement("span");
    const isTransaction = record.transaction_id !== undefined;
    label.textContent = record.title + " · " + (isTransaction ? record.transaction_status : record.status);
    row.append(label);
    if (record.status !== "removed" && record.item_status !== "removed") {
        const details = actionButton("View Details", () => showDetails(record.item_id, details));
        row.append(" ", details);
    }
    if (isTransaction && record.seller_id === activityUser.user_id &&
        ["pending", "reserved"].includes(record.transaction_status) && record.item_status === "reserved") {
        row.append(" ", actionButton("Cancel reservation", event => changeTransaction(event, record, "cancelled")));
        row.append(" ", actionButton("Confirm sale", event => changeTransaction(event, record, "completed")));
    }
     if (!isTransaction && record.seller_id === activityUser.user_id) {
        if (record.status === "available") {
            row.append(" ", actionButton("Delist", event => changeItemStatus(event, record, "removed")));
        } else if (record.status === "removed") {
            row.append(" ", actionButton("Relist", event => changeItemStatus(event, record, "available")));
        }
    } 
  return row;
}
async function changeItemStatus(event, record, status) {
    const label = status === "removed" ? "Delist this item?" : "Relist this item?";
    if (!window.confirm(label)) return;

    const button = event.currentTarget;
    button.disabled = true;

    try {
        await post("/api/items/" + record.item_id + "/status", {status}, "PATCH");
        get("activityFeedback").textContent = status === "removed" ? "Item delisted." : "Item relisted.";
        await Promise.all([reloadActivity(), loadItems()]);
    } catch (error) {
        get("activityFeedback").textContent = error.message;
    } finally {
        button.disabled = false;
    }
}

async function loadActivityList(list) {
    const version = activityVersion;
    const user = activityUser;
    list.more.disabled = true;
    try {
        const {data} = await api(list.path + "?page=" + list.page);
        if (version !== activityVersion || user !== activityUser) return;
        list.list.append(...data.map(activityRow));
        if (list.page === 1 && !data.length) {
            const empty = document.createElement("li");
            empty.textContent = "No records yet.";
            list.list.append(empty);
        }
        list.more.hidden = data.length < 20;
        list.page++;
    } catch (error) {
        if (version === activityVersion && user === activityUser) {
            get("activityFeedback").textContent = error.message;
        }
    } finally {
        if (version === activityVersion) list.more.disabled = false;
    }
}

function reloadActivity() {
    if (!activityUser) return;
    activityVersion++;
    for (const list of activityLists) {
        list.page = 1;
        list.list.replaceChildren();
        list.more.hidden = true;
    }
    return Promise.all(activityLists.map(loadActivityList));
}

async function changeTransaction(event, record, status) {
    const label = status === "completed" ? "Confirm this sale?" : "Cancel this reservation?";
    if (!window.confirm(label)) return;
    const button = event.currentTarget;
    button.disabled = true;
    try {
        await post("/api/transactions/" + record.transaction_id + "/status", {status}, "PATCH");
        get("activityFeedback").textContent = status === "completed" ? "Sale confirmed." : "Reservation cancelled.";
        await Promise.all([reloadActivity(), loadItems()]);
    } catch (error) {
        get("activityFeedback").textContent = error.message;
    } finally {
        button.disabled = false;
    }
}

get("reserveBuyer").addEventListener("click", async event => {
    const item = inquiryItem;
    if (!item || !buyerSelect.value) return;
    const button = event.currentTarget;
    button.disabled = true;
    try {
        await post("/api/items/" + item.item_id + "/reservation", {buyer_id: Number(buyerSelect.value)});
        if (inquiryItem === item) {
            item.status = "reserved";
            get("modalStatus").textContent = item.status;
            button.hidden = true;
            get("inquiryFeedback").textContent = "Item reserved.";
        }
        await Promise.all([reloadActivity(), loadItems()]);
    } catch (error) {
        if (inquiryItem === item) get("inquiryFeedback").textContent = error.message;
    } finally {
        button.disabled = false;
    }
});

inquiryForm.addEventListener("submit", sendInquiry);
get("moreMessages").addEventListener("click", loadMessages);
get("refreshActivity").addEventListener("click", reloadActivity);
for (const list of activityLists) list.more.addEventListener("click", () => loadActivityList(list));
