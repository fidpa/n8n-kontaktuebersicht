// Ersetzt im Durchlauf die Messages API. Läuft im Container von n8n, damit kein Netz dazwischenliegt.
// /tmp/steuerung.json: Liste von Regeln { enthaelt, status, stop_reason, ms }, die erste passende gilt.
// /tmp/anfragen.jsonl: eine Zeile je Anfrage.
const fs = require('fs');
const lesen = () => { try { return JSON.parse(fs.readFileSync('/tmp/steuerung.json', 'utf8')); } catch { return []; } };

const einordnen = (text) => {
  const fund = /swollen|rash|nausées/i.exec(text);
  return { kategorie: fund ? 'nebenwirkung' : 'keine', begruendung: 'Attrappe', auszug: fund ? fund[0] : '' };
};
const verdichten = (text) => ({
  kurzbild: 'Attrappe', letzte_interaktionen: [], vorschlaege: [],
  offene_punkte: [...text.matchAll(/^<nachricht-\w+ kennung="([^"]+)"/gm)].map(m => ({ text: 'Punkt', quellen: [m[1]] })),
});

require('http').createServer((anfrage, antwort) => {
  let roh = '';
  anfrage.on('data', d => { roh += d; });
  anfrage.on('end', () => {
    const a = JSON.parse(roh), text = a.messages[0].content;
    const uebersicht = text.startsWith('Zielsprache');
    fs.appendFileSync('/tmp/anfragen.jsonl', JSON.stringify({ uebersicht, text, schluessel: anfrage.headers['x-api-key'] }) + '\n');
    const regel = lesen().find(r => text.includes(r.enthaelt)) || {};
    setTimeout(() => {
      antwort.writeHead(regel.status || 200, { 'content-type': 'application/json' });
      antwort.end(JSON.stringify(regel.status
        ? { type: 'error', error: { type: 'attrappe', message: `Attrappe ${regel.status}` } }
        : { type: 'message', stop_reason: regel.stop_reason || 'end_turn',
            content: regel.stop_reason ? [] : [{ type: 'text', text: JSON.stringify(uebersicht ? verdichten(text) : einordnen(text)) }] }));
    }, regel.ms || 0);
  });
}).listen(9999, '127.0.0.1');
