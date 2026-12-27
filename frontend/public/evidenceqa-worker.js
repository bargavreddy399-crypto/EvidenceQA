// Module worker. No inference endpoint, token or document upload.
let models
async function loadModels() {
  const {pipeline, env, AutoTokenizer, AutoModelForSequenceClassification} =
    await import('https://cdn.jsdelivr.net/npm/@huggingface/transformers@3.7.2/dist/transformers.min.js')
  env.allowLocalModels = false
  env.backends.onnx.wasm.numThreads = 1
  const options = {device:'wasm', dtype:'q8'}
  const qa = await pipeline('question-answering','onnx-community/mobilebert-uncased-squad-v2-ONNX',options)
  const name = 'Xenova/mobilebert-uncased-mnli'
  const tokenizer = await AutoTokenizer.from_pretrained(name)
  const nli = await AutoModelForSequenceClassification.from_pretrained(name,options)
  return {qa, tokenizer, nli}
}

function statement(question, answer) {
  const q = question.trim().replace(/[?]+$/, '').trim()
  const a = answer.trim().replace(/\.$/, '')
  let m = q.match(/^(?:which|what) (?:dataset|model|algorithm|method|language|tool) ((?:is|was|are|were) .+)$/i)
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

self.onmessage = async ({data:{question,text}}) => {
  try {
    models ||= loadModels()
    const {qa,tokenizer,nli} = await models
    const context = text.trim().split(/\s+/).slice(0,180).join(' ')
    const prediction = await qa(question,context)
    const span = (prediction.answer || '').trim()
    const start = context.toLowerCase().indexOf(span.toLowerCase())
    if (!span || start<0) return self.postMessage({error:'No matching answer span. Review the retrieved text below.'})
    const answer = context.slice(start,start+span.length)
    const claim = statement(question,answer)
    const input = tokenizer(context,{text_pair:claim})
    if (input.input_ids.dims.at(-1)>512) return self.postMessage({error:'Passage and claim too long. Try a shorter passage.'})
    const {logits} = await nli(input)
    self.postMessage({answer,claim,context,start,...decide(Array.from(logits.data),nli.config.id2label)})
  } catch (err) {
    models = null
    self.postMessage({error:'Browser model unavailable. Check your connection and retry. Local retrieval is still available.'})
  }
}
