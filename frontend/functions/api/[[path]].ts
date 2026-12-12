interface Env {
  API_ORIGIN?: string;
}

export const onRequest = async (context: { request: Request; env: Env }) => {
  const { request, env } = context;
  const url = new URL(request.url);
  const origin = (env.API_ORIGIN || "https://api-datalab.orqenium.com").replace(/\/$/, "");
  const upstreamUrl = `${origin}${url.pathname}${url.search}`;

  const headers = new Headers(request.headers);
  headers.delete("host");

  return fetch(upstreamUrl, {
    method: request.method,
    headers,
    body: request.method === "GET" || request.method === "HEAD" ? undefined : request.body,
    redirect: "manual",
  });
};
