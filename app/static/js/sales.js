/* Client-side cart for the "New sale" screen.
 * The server remains the source of truth: it validates stock, prices and tax. */
(function () {
  "use strict";

  var productSelect = document.getElementById("product-select");
  var qtyInput = document.getElementById("quantity");
  var addBtn = document.getElementById("add-item");
  var cartBody = document.getElementById("cart-body");
  var cartEmpty = document.getElementById("cart-empty");
  var hidden = document.getElementById("items_json");
  var form = document.getElementById("sale-form");
  var discountKind = document.getElementById("discount_kind");
  var discountValue = document.getElementById("discount_value");

  if (!productSelect || !addBtn || !form) {
    return;
  }

  var cart = [];

  function money(cents) {
    return "\u09F3" + (cents / 100).toFixed(2);
  }

  function cell(text, className) {
    var td = document.createElement("td");
    td.textContent = text;
    if (className) {
      td.className = className;
    }
    return td;
  }

  function subtotal() {
    return cart.reduce(function (sum, item) {
      return sum + item.price * item.quantity;
    }, 0);
  }

  function updatePreview() {
    var sub = subtotal();
    var kind = discountKind ? discountKind.value : "none";
    var raw = parseFloat((discountValue && discountValue.value) || "0");
    if (isNaN(raw) || raw < 0) {
      raw = 0;
    }
    var discount = 0;
    if (kind === "percentage" || kind === "seasonal") {
      discount = Math.round((sub * Math.min(raw, 100)) / 100);
    } else if (kind === "flat") {
      discount = Math.min(sub, Math.round(raw * 100));
    }
    var node = document.getElementById("preview-subtotal");
    if (node) {
      node.textContent = money(sub);
    }
    node = document.getElementById("preview-discount");
    if (node) {
      node.textContent = money(discount);
    }
    node = document.getElementById("preview-tax");
    if (node) {
      node.textContent = "calculated at checkout";
    }
    node = document.getElementById("preview-total");
    if (node) {
      node.textContent = money(sub - discount) + " + VAT";
    }
  }

  function render() {
    cartBody.innerHTML = "";
    cart.forEach(function (item, index) {
      var tr = document.createElement("tr");
      tr.appendChild(cell(item.name, "px-4 py-2 text-slate-700"));
      tr.appendChild(cell(money(item.price), "px-4 py-2 text-right"));
      tr.appendChild(cell(String(item.quantity), "px-4 py-2 text-right"));
      tr.appendChild(cell(money(item.price * item.quantity), "px-4 py-2 text-right font-medium"));

      var actions = document.createElement("td");
      actions.className = "px-4 py-2 text-right";
      var remove = document.createElement("button");
      remove.type = "button";
      remove.textContent = "Remove";
      remove.className = "text-xs text-rose-600 hover:underline";
      remove.setAttribute("data-index", String(index));
      actions.appendChild(remove);
      tr.appendChild(actions);

      cartBody.appendChild(tr);
    });
    cartEmpty.style.display = cart.length ? "none" : "block";
    hidden.value = JSON.stringify(
      cart.map(function (item) {
        return { product_id: item.product_id, quantity: item.quantity };
      })
    );
    updatePreview();
  }

  addBtn.addEventListener("click", function () {
    var option = productSelect.options[productSelect.selectedIndex];
    if (!option || !option.value) {
      window.alert("Choose a product first.");
      return;
    }
    var qty = parseInt(qtyInput.value || "0", 10);
    if (!qty || qty < 1) {
      window.alert("Quantity must be at least 1.");
      return;
    }
    var productId = parseInt(option.value, 10);
    var stock = parseInt(option.getAttribute("data-stock") || "0", 10);
    var existing = null;
    for (var i = 0; i < cart.length; i += 1) {
      if (cart[i].product_id === productId) {
        existing = cart[i];
        break;
      }
    }
    var already = existing ? existing.quantity : 0;
    if (qty + already > stock) {
      window.alert("Not enough stock for " + option.getAttribute("data-name") + ".");
      return;
    }
    if (existing) {
      existing.quantity += qty;
    } else {
      cart.push({
        product_id: productId,
        name: option.getAttribute("data-name"),
        price: parseInt(option.getAttribute("data-price"), 10),
        quantity: qty
      });
    }
    qtyInput.value = "1";
    productSelect.selectedIndex = 0;
    render();
  });

  cartBody.addEventListener("click", function (event) {
    var button = event.target.closest("button[data-index]");
    if (!button) {
      return;
    }
    cart.splice(parseInt(button.getAttribute("data-index"), 10), 1);
    render();
  });

  if (discountKind) {
    discountKind.addEventListener("change", updatePreview);
  }
  if (discountValue) {
    discountValue.addEventListener("input", updatePreview);
  }

  form.addEventListener("submit", function (event) {
    if (cart.length === 0) {
      event.preventDefault();
      window.alert("Add at least one item before creating the invoice.");
      return;
    }
    hidden.value = JSON.stringify(
      cart.map(function (item) {
        return { product_id: item.product_id, quantity: item.quantity };
      })
    );
  });

  render();
})();
