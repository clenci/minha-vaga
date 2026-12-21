// Lista de resultados do LinkedIn: devolve uma linha por cartão, `<id>\t<linhas do cartão separadas por ¶>`.
// Sem cartões, devolve `#vazio\t<início do texto da página>`. Só lê a página: não clica, não grava, não chama rede.
// A saída é longa para o limite do navegador: fica em window.__l e é lida em fatias (ver o playbook).
window.__l = (() => {
  const linhas = [], vistos = new Set();
  const adiciona = (id, el) => {
    if (!id || vistos.has(id) || !el) return;
    vistos.add(id);
    linhas.push(id + '\t' + el.innerText.split('\n').map(s => s.trim()).filter(Boolean).join(' ¶ '));
  };
  document.querySelectorAll('[componentkey^="job-card-component-ref-"]').forEach(el => {
    adiciona((el.getAttribute('componentkey').match(/(\d+)$/) || [])[1], el);
  });
  document.querySelectorAll('a[href*="/jobs/view/"]').forEach(a => {
    const id = (a.getAttribute('href').match(/\/jobs\/view\/(\d+)/) || [])[1];
    adiciona(id, a.closest('li') || a.closest('[data-job-id]') || a.parentElement);
  });
  return linhas.length ? linhas.join('\n') : '#vazio\t' + document.body.innerText.slice(0, 200).replace(/\n+/g, ' ¶ ');
})();
window.__l.length;
