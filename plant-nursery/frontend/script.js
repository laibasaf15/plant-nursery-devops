
const API = "/api";

let plants = [];
let sales = [];
let toastTimer;

async function apiRequest(path, options = {}) {
    const response = await fetch(`${API}${path}`, {
        ...options,
        headers: {
            "Content-Type": "application/json",
            ...(options.headers || {})
        }
    });

    const data = await response.json().catch(() => ({}));

    if (!response.ok) {
        throw new Error(data.error || "Something went wrong.");
    }

    return data;
}

function showToast(message, isError = false) {
    const toast = document.getElementById("toast");
    toast.textContent = message;
    toast.classList.remove("hidden", "error");

    if (isError) toast.classList.add("error");

    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => toast.classList.add("hidden"), 3500);
}

function escapeHTML(value) {
    return String(value ?? "").replace(/[&<>"']/g, character => ({
        "&": "&amp;",
        "<": "&lt;",
        ">": "&gt;",
        '"': "&quot;",
        "'": "&#39;"
    })[character]);
}

function formatMoney(value) {
    return "Rs " + Number(value || 0).toLocaleString("en-PK", {
        minimumFractionDigits: 2,
        maximumFractionDigits: 2
    });
}

function showSection(section) {
    document.querySelectorAll(".page-section").forEach(element => {
        element.classList.add("hidden");
    });

    document.getElementById(`${section}-section`).classList.remove("hidden");

    document.querySelectorAll(".nav-link").forEach(button => {
        button.classList.toggle("active", button.dataset.section === section);
    });

    const headings = {
        dashboard: "Dashboard",
        plants: "Plant Inventory",
        sales: "Sales Management"
    };

    document.getElementById("page-heading").textContent = headings[section];

    if (section === "dashboard") loadDashboard();
    if (section === "plants") loadPlants();
    if (section === "sales") loadSalesPage();
}

async function loadDashboard() {
    try {
        const [stats, allPlants] = await Promise.all([
            apiRequest("/dashboard"),
            apiRequest("/plants")
        ]);

        plants = allPlants;

        document.getElementById("varieties-count").textContent = stats.varieties;
        document.getElementById("stock-count").textContent =
            Number(stats.stock).toLocaleString();
        document.getElementById("low-stock-count").textContent = stats.low_stock;
        document.getElementById("revenue-count").textContent =
            formatMoney(stats.revenue);

        const recent = allPlants.slice(0, 5);
        document.getElementById("recent-plants").innerHTML = recent.length
            ? recent.map(plant => `
                <tr>
                    <td><span class="plant-name">${escapeHTML(plant.name)}</span></td>
                    <td>${escapeHTML(plant.category)}</td>
                    <td>${formatMoney(plant.price)}</td>
                    <td><span class="stock-pill ${plant.quantity <= 5 ? "low" : ""}">
                        ${plant.quantity}
                    </span></td>
                </tr>
            `).join("")
            : '<tr><td colspan="4" class="empty-state">No plants added yet. Add your first plant from inventory.</td></tr>';

    } catch (error) {
        showToast(`Dashboard could not load: ${error.message}`, true);
    }
}

async function loadPlants() {
    try {
        const search = document.getElementById("plant-search").value.trim();
        const category = document.getElementById("category-filter").value;

        const params = new URLSearchParams();
        if (search) params.set("search", search);
        if (category) params.set("category", category);

        plants = await apiRequest(`/plants?${params.toString()}`);

        document.getElementById("plants-table").innerHTML = plants.length
            ? plants.map(plant => `
                <tr>
                    <td>
                        <div class="plant-name">${escapeHTML(plant.name)}</div>
                        <div class="plant-subtitle">Plant ID: ${plant.id}</div>
                    </td>
                    <td><span class="category-pill">${escapeHTML(plant.category)}</span></td>
                    <td>${formatMoney(plant.price)}</td>
                    <td><span class="stock-pill ${plant.quantity <= 5 ? "low" : ""}">
                        ${plant.quantity}
                    </span></td>
                    <td>${escapeHTML(plant.sunlight || "Not specified")}</td>
                    <td>${escapeHTML(plant.watering || "Not specified")}</td>
                    <td>
                        <button class="table-action" onclick="editPlant(${plant.id})">Edit</button>
                        <button class="table-action delete" onclick="deletePlant(${plant.id})">Delete</button>
                    </td>
                </tr>
            `).join("")
            : '<tr><td colspan="7" class="empty-state">No plants found. Try a different search or add a plant.</td></tr>';

    } catch (error) {
        showToast(`Inventory could not load: ${error.message}`, true);
    }
}

function openPlantForm(plant = null) {
    const form = document.getElementById("plant-form");
    form.reset();

    document.getElementById("plant-id").value = plant ? plant.id : "";
    document.getElementById("plant-form-title").textContent =
        plant ? "Edit plant details" : "Add a new plant";

    if (plant) {
        document.getElementById("plant-name").value = plant.name;
        document.getElementById("plant-category").value = plant.category;
        document.getElementById("plant-price").value = plant.price;
        document.getElementById("plant-quantity").value = plant.quantity;
        document.getElementById("plant-sunlight").value = plant.sunlight || "";
        document.getElementById("plant-watering").value = plant.watering || "";
    }

    document.getElementById("plant-form-panel").classList.remove("hidden");
    document.getElementById("plant-form-panel").scrollIntoView({
        behavior: "smooth",
        block: "start"
    });
}

function closePlantForm() {
    document.getElementById("plant-form-panel").classList.add("hidden");
    document.getElementById("plant-form").reset();
}

function editPlant(id) {
    const plant = plants.find(item => item.id === id);

    if (!plant) {
        showToast("Plant details could not be found. Refresh the inventory.", true);
        return;
    }

    openPlantForm(plant);
}

document.getElementById("plant-form").addEventListener("submit", async event => {
    event.preventDefault();

    const id = document.getElementById("plant-id").value;

    const payload = {
        name: document.getElementById("plant-name").value.trim(),
        category: document.getElementById("plant-category").value,
        price: Number(document.getElementById("plant-price").value),
        quantity: Number(document.getElementById("plant-quantity").value),
        sunlight: document.getElementById("plant-sunlight").value,
        watering: document.getElementById("plant-watering").value
    };

    try {
        await apiRequest(id ? `/plants/${id}` : "/plants", {
            method: id ? "PUT" : "POST",
            body: JSON.stringify(payload)
        });

        closePlantForm();
        showToast(id ? "Plant updated successfully." : "Plant added successfully.");

        await loadPlants();
        await loadDashboard();

    } catch (error) {
        showToast(error.message, true);
    }
});

async function deletePlant(id) {
    const plant = plants.find(item => item.id === id);

    if (!plant || !confirm(`Delete "${plant.name}" from inventory?`)) {
        return;
    }

    try {
        await apiRequest(`/plants/${id}`, { method: "DELETE" });
        showToast("Plant deleted successfully.");

        await loadPlants();
        await loadDashboard();

    } catch (error) {
        showToast(error.message, true);
    }
}

async function loadSalesPage() {
    try {
        plants = await apiRequest("/plants");

        const availablePlants = plants.filter(plant => plant.quantity > 0);
        document.getElementById("sale-plant").innerHTML =
            '<option value="">Select a plant</option>' +
            availablePlants.map(plant => `
                <option value="${plant.id}">
                    ${escapeHTML(plant.name)} · ${formatMoney(plant.price)} · Stock: ${plant.quantity}
                </option>
            `).join("");

        document.getElementById("sale-quantity").value = "";
        updateSaleTotal();

        await loadSales();

    } catch (error) {
        showToast(`Sales page could not load: ${error.message}`, true);
    }
}

function updateSaleTotal() {
    const plantId = Number(document.getElementById("sale-plant").value);
    const quantity = Number(document.getElementById("sale-quantity").value);
    const plant = plants.find(item => item.id === plantId);

    const total = plant && quantity > 0 ? plant.price * quantity : 0;

    document.getElementById("sale-total").textContent = formatMoney(total);
}

document.getElementById("sale-plant").addEventListener("change", updateSaleTotal);
document.getElementById("sale-quantity").addEventListener("input", updateSaleTotal);

document.getElementById("sale-form").addEventListener("submit", async event => {
    event.preventDefault();

    const plantId = Number(document.getElementById("sale-plant").value);
    const quantity = Number(document.getElementById("sale-quantity").value);

    if (!plantId || !Number.isInteger(quantity) || quantity <= 0) {
        showToast("Select a plant and enter a valid whole-number quantity.", true);
        return;
    }

    try {
        const result = await apiRequest("/sales", {
            method: "POST",
            body: JSON.stringify({
                plant_id: plantId,
                quantity: quantity
            })
        });

        showToast(`Sale recorded. Total: ${formatMoney(result.total)}`);

        await loadSalesPage();
        await loadDashboard();

    } catch (error) {
        showToast(error.message, true);
    }
});

async function loadSales() {
    try {
        sales = await apiRequest("/sales");

        document.getElementById("sales-table").innerHTML = sales.length
            ? sales.map(sale => `
                <tr>
                    <td>#${sale.id}</td>
                    <td class="plant-name">${escapeHTML(sale.plant_name)}</td>
                    <td>${sale.quantity}</td>
                    <td>${formatMoney(sale.unit_price)}</td>
                    <td>${formatMoney(sale.total)}</td>
                    <td>${new Date(sale.sold_at).toLocaleString()}</td>
                </tr>
            `).join("")
            : '<tr><td colspan="6" class="empty-state">No sales recorded yet.</td></tr>';

    } catch (error) {
        showToast(`Sales history could not load: ${error.message}`, true);
    }
}

document.querySelectorAll(".nav-link").forEach(button => {
    button.addEventListener("click", () => showSection(button.dataset.section));
});

let searchTimer;

document.getElementById("plant-search").addEventListener("input", () => {
    clearTimeout(searchTimer);
    searchTimer = setTimeout(loadPlants, 250);
});

document.getElementById("category-filter").addEventListener("change", loadPlants);

loadDashboard();
