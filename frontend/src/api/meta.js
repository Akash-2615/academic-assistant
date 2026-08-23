export async function fetchProviders() {
  const res = await fetch("/api/meta/providers");
  if (!res.ok) throw new Error("Could not load provider list from the backend.");
  return res.json();
}

/** The routing rulebook Auto-Route applies, served by the backend so the UI
 *  shows the same rules the router actually ran. */
export async function fetchRulebook() {
  const res = await fetch("/api/meta/rulebook");
  if (!res.ok) throw new Error("Could not load the routing rulebook from the backend.");
  return res.json();
}
