import { apiRequest } from '../api/client'

export function infer(question,sources,claimOnly=false) {
  return new Promise((resolve,reject)=>{
    const worker = new Worker('/evidenceqa-worker.js?v=3',{type:'module'})
    const stop = () => { clearTimeout(timer); worker.terminate() }
    const fail = () => { stop(); reject(new Error('Browser AI unavailable. Check your connection.')) }
    const timer = setTimeout(fail,180000)
    worker.onerror = fail
    worker.onmessage = ({data}) => {
      stop()
      if (data.error) reject(new Error(data.error))
      else resolve(data)
    }
    worker.postMessage({question,passages:sources.map(p=>p.text),claimOnly})
  })
}

export async function saveBrowserAnswer(result) {
  const ranked = [...(result.retrieved_bm25 || []), ...(result.retrieved_tfidf || [])]
  const sources = ranked.filter((p,i)=>p.text?.trim() && ranked.findIndex(x=>x.passage_id===p.passage_id)===i).slice(0,3)
  if (!sources.length) return result
  const out = await infer(result.question_text,sources)
  const source = sources[out.index]
  // Map the whitespace-normalized worker span back to the original PDF text.
  const words = [...source.text.matchAll(/\S+/gu)]
  const offsets = []
  for (const m of words) {
    if (offsets.length) offsets.push(m.index-1)
    for(let i=0;i<m[0].length;i++) offsets.push(m.index+i)
    if (offsets.length >= out.start+out.answer.length) break
  }
  const start = offsets[out.start]
  const end = offsets[out.start+out.answer.length-1]+1
  const answer = source.text.slice(start,end)
  if (answer.replace(/\s+/gu,' ')!==out.answer) throw new Error('Source text changed. Please retry.')
  const passage_id = source.passage_id
  return apiRequest('/api/qa/history/'+result.question_id+'/import-ai-results',{
    method:'POST',
    body:{
      schema_version:'evidenceqa_browser_v1',
      question_id:result.question_id,question_text:result.question_text,
      candidates:[{passage_id,answer,start,end,score:out.score}],
      verification:{passage_id,claim:out.claim,...out.scores}
    }
  })
}
