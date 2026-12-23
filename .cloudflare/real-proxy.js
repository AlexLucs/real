// Worker "real-proxy" da Cloudflare, na rota scire.win/real*: serve só os arquivos
// da página, com 404 próprio.
// Cópia para consulta: o que vale é o código publicado na Cloudflare. Mudar este
// arquivo não publica nada; ao alterar o Worker lá, atualize esta cópia.
// Fica numa pasta com ponto para o GitHub Pages não o publicar no site.
const ORIGEM = "https://alexlucs.github.io";

// Arquivos que a página usa. Um arquivo novo na página precisa entrar aqui.
const ARQUIVOS = new Set(["/real/", "/real/index.html", "/real/nota.jpg", "/real/favicon.ico"]);
const FONTES = /^\/real\/fonts\/[\w.-]+$/;

// Só estes cabeçalhos da origem chegam ao visitante.
const CABECALHOS = ["content-type", "content-length", "cache-control", "etag", "last-modified"];

const naoEncontrada = () =>
  new Response("Página não encontrada.", {
    status: 404,
    headers: { "content-type": "text/plain; charset=utf-8" },
  });

export default {
  async fetch(request) {
    const url = new URL(request.url);

    // A página usa caminhos relativos (nota.jpg, fonts/...), então precisa da barra final
    if (url.pathname === "/real") {
      return Response.redirect(`${url.origin}/real/${url.search}`, 301);
    }

    if (!ARQUIVOS.has(url.pathname) && !FONTES.test(url.pathname)) return naoEncontrada();

    const resp = await fetch(ORIGEM + url.pathname);
    if (resp.status === 404) return naoEncontrada();
    if (!resp.ok) return new Response("Página indisponível. Tente de novo em instantes.", {
      status: 502,
      headers: { "content-type": "text/plain; charset=utf-8" },
    });

    const headers = new Headers();
    for (const nome of CABECALHOS) {
      const valor = resp.headers.get(nome);
      if (valor) headers.set(nome, valor);
    }
    // A Cloudflare entrega o corpo já descomprimido; o tamanho comprimido não vale mais
    if (resp.headers.has("content-encoding")) headers.delete("content-length");
    return new Response(resp.body, { status: 200, headers });
  },
};
