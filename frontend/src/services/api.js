async function request(path, options = {}) {
  let response;

  try {
    response = await fetch(path, {
      ...options,
      headers: {
        Accept: "application/json",
        "Content-Type": "application/json",
        ...options.headers,
      },
    });
  } catch {
    throw new Error("Cannot reach the tracking service. Check that the backend is running.");
  }

  const body = await response.json().catch(() => null);
  if (!response.ok) {
    const detail = body?.detail;
    const message =
      typeof detail === "string"
        ? detail
        : detail?.message || "The tracking request could not be completed.";
    throw new Error(message);
  }

  return body;
}

export function getHealth() {
  return request("/api/health");
}

export function getCarriers() {
  return request("/api/carriers");
}

export function resolveCarrier(companyName) {
  return request(`/api/carriers/resolve/${encodeURIComponent(companyName)}`);
}

export function trackContainer(containerId, shippingCompany) {
  return request("/api/track", {
    method: "POST",
    body: JSON.stringify({
      container_id: containerId,
      shipping_company: shippingCompany,
    }),
  });
}
