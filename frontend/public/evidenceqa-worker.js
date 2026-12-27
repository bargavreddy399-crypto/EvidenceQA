// Module worker. No inference endpoint, token or document upload.
let models
async function loadModels(claimOnly) {
  const {pipeline, env, AutoTokenizer, AutoModelForSequenceClassification} =
    await import('https://cdn.jsdelivr.net/npm/@huggingface/transformers@3.7.2/dist/transformers.min.js')
  env.allowLocalModels = false
  env.backends.onnx.wasm.numThreads = 1
  const options = {device:'wasm', dtype:'q8'}
  const qa = claimOnly ? null : await pipeline('question-answering','onnx-community/mobilebert-uncased-squad-v2-ONNX',options)
  const name = 'Xenova/mobilebert-uncased-mnli'
  const tokenizer = await AutoTokenizer.from_pretrained(name)
  const nli = await AutoModelForSequenceClassification.from_pretrained(name,options)
  return {qa, tokenizer, nli}
}

function statement(question, answer) {
  const q = question.trim().replace(/[?]+$/, '').trim()
  const a = answer.trim().replace(/\.$/, '')
  // Turn count questions into factual claims without adding the expected label.
  let m = q.match(/^how many (.+?) (?:are|were) (?:included )?in (.+)$/i)
  if (m) return m[2]+' contains '+a+' '+m[1]+'.'
  m = q.match(/^how many (.+?) (are|were) included$/i)
  if (m) return a+' '+m[1]+' '+m[2]+' included.'
  m = q.match(/^how many (.+?) (?:does|did) (.+?) (?:contain|include|have)$/i)
  if (m) return m[2]+' contains '+a+' '+m[1]+'.'
  m = q.match(/^(?:which|what) (?:dataset|model|algorithm|method|language|tool) ((?:is|was|are|were) .+)$/i)
  if (m) return a+' '+m[1]+'.'
  m = q.match(/^who (.+)$/i)
  if (m) return a+' '+m[1]+'.'
  m = q.match(/^(what|when|where) (is|was|are|were) (.+)$/i)
  if (m) return m[3]+' '+m[2]+({when:' in ',where:' in '}[m[1].toLowerCase()] || ' ')+a+'.'
  return 'The answer to "'+q+'?" is '+a+'.'
}

function decide(logits,labels) {
  const exp = logits.map(x=>Math.exp(x-Math.max(...logits)))
  const total = exp.reduce((s,x)=>s+x,0)
  const scores = Object.fromEntries(exp.map((x,i)=>[labels[i].toLowerCase(), x/total]))
  const {entailment:e, contradiction:c, neutral:n} = scores
  if (![e,c,n].every(Number.isFinite)) throw Error('Unexpected label mapping')
  const verdict = e>=.6 && e-c>=.1 ? 'Supported' :
    c>=.6 && c-e>=.1 ? 'Contradicted' : 'Insufficient evidence'
  return {scores, verdict}
}

// Match tokenizer spacing around punctuation, preserving original source offsets.
// Never substitute a generated answer or match a fragment inside a word.
function locate(context, decoded) {
  const parts = decoded?.trim().match(/[\p{L}\p{M}\p{N}]+|[^\s]/gu)
  if (!parts || !/[\p{L}\p{N}]/u.test(decoded) || parts.length>80) return null
  const word = x=>/[\p{L}\p{M}\p{N}]/u.test(x)
  const pattern = parts.map((part,i)=>{
    const gap = i===0 ? '' : word(parts[i-1]) && word(part) ? '\\s+' : '\\s*'
    return gap + part.replace(/[.*+?^${}()|[\]\\]/g,'\\$&')
  }).join('')
  const edge = '[\\p{L}\\p{M}\\p{N}]'
  const found = new RegExp((word(parts[0])?'(?<!'+edge+')':'')+pattern+
    (word(parts.at(-1))?'(?!'+edge+')':''),'iu').exec(context)
  return found && {start:found.index,answer:found[0]}
}

self.onmessage = async ({data:{question,passages,claimOnly}}) => {
  try {
    models ||= loadModels(claimOnly)
    const {qa,tokenizer,nli} = await models
    for (const [index,text] of passages.entries()) {
      const context = text.trim().split(/\s+/).slice(0,180).join(' ')
      if (claimOnly) {
        const input = tokenizer(context,{text_pair:question})
        if (input.input_ids.dims.at(-1)>512) return self.postMessage({error:'Please shorten the claim or passage.'})
        const {logits} = await nli(input)
        return self.postMessage({index,...decide(Array.from(logits.data),nli.config.id2label)})
      }
      const raw = await qa(question,context,{top_k:3})
      const predictions = Array.isArray(raw) ? raw : [raw]
      if (!predictions[0]?.answer?.trim()) continue
      const match = predictions.map(p=>{
        const span = locate(context,p?.answer)
        return span && Number.isFinite(p.score) ? {...span,score:p.score} : null
      }).find(Boolean)
      if (!match) continue
      const claim = statement(question,match.answer)
      const input = tokenizer(context,{text_pair:claim})
      if (input.input_ids.dims.at(-1)>512) continue
      const {logits} = await nli(input)
      return self.postMessage({...match,index,claim,context,...decide(Array.from(logits.data),nli.config.id2label)})
    }
    self.postMessage({error:'No source-matched answer in the checked passages. Try a narrower question or review the local results below.'})
  } catch {
    models = null
    self.postMessage({error:'Browser model unavailable. Check your connection and retry. Local retrieval is still available.'})
  }
}
