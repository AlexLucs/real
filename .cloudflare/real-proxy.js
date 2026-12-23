// Worker "real-proxy" da Cloudflare, na rota scire.win/real*.
// Cópia para consulta: o que vale é o código publicado na Cloudflare. Mudar este
// arquivo não publica nada; ao alterar o Worker lá, atualize esta cópia.
// Fica numa pasta com ponto para o GitHub Pages não o publicar no site.

export default {
  async fetch(request) {
    const url = new URL(request.url);

    // A página usa caminhos relativos (nota.jpg, fonts/...), então precisa da barra final
    if (url.pathname === "/real") {
      return Response.redirect(`${url.origin}/real/${url.search}`, 301);
    }

    const origem = "https://alexlucs.github.io";
    const resp = await fetch(origem + url.pathname + url.search, { redirect: "manual" });

    // Se o GitHub redirecionar, mantém o visitante no scire.win
    const headers = new Headers(resp.headers);
    const loc = headers.get("location");
    if (loc) headers.set("location", loc.replace(origem, url.origin));

    return new Response(resp.body, { status: resp.status, headers });
  },
};
