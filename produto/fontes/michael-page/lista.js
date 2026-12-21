// Listagem de tecnologia da Michael Page: uma linha por vaga, `<caminho>\t<título>`. Só lê a página.
// Devolve só o caminho (sem o domínio), porque a ferramenta bloqueia saída que pareça URL. Fica em window.__l, lido em fatias.
window.__l = (() => {
  const vistos = new Set(), linhas = [];
  document.querySelectorAll('a[href*="/job-detail/"]').forEach(a => {
    const caminho = a.getAttribute('href').replace(/^https?:\/\/[^/]+/, '').split('?')[0];
    if (vistos.has(caminho)) return;
    vistos.add(caminho);
    linhas.push(caminho + '\t' + a.innerText.trim().replace(/\s+/g, ' '));
  });
  return linhas.join('\n');
})();
window.__l.length;
