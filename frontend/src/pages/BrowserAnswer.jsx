import React, {useEffect, useState} from 'react'

export default function BrowserAnswer({result}) {
  const [out,setOut] = useState(null)
  const source = result.retrieved_bm25?.[0] || result.retrieved_tfidf?.[0]
  useEffect(()=>{
    if (!source?.text) return
    let worker, timeout
    const stop = ()=>{ clearTimeout(timeout); worker?.terminate() }
    const fail = ()=>{stop(); setOut({error:'Browser AI stopped. Check internet access or use the local result below.'})}
    try {
      worker = new Worker('/evidenceqa-worker.js',{type:'module'})
      worker.onmessage = ({data})=>{stop();setOut(data)}
      worker.onerror = fail
      timeout = setTimeout(fail,180000)
      worker.postMessage({question:result.question_text,text:source.text})
    } catch { fail() }
    return stop
  },[source,result.question_text])
  if (!source?.text) return <p>No passage available for Browser AI.</p>
  return <section className="card p-5 space-y-3" aria-live="polite">
    <h2 className="font-bold">Browser AI · MobileBERT · Preview</h2>
    {!out ? <p>Loading compact models and checking the first passage…</p> :
     out.error ? <p>{out.error}</p> : <>
       <p className="text-xl font-semibold">{out.answer}</p>
       <p><strong>{out.verdict}</strong> · Claim checked: {out.claim}</p>
       <p className="text-sm">{Object.entries(out.scores).map(([key,v])=>key+' '+(100*v).toFixed(1)+'%').join(' · ')}</p>
       <p>{source.document_title} {source.page_number != null && '· Page '+source.page_number}</p>
       <p>{out.context.slice(0,out.start)}<mark>{out.answer}</mark>{out.context.slice(out.start+out.answer.length)}</p>
       <small>Check the claim wording. This prediction covers only the displayed passage. Browser results are temporary. Saved results below use the original workflow.</small>
     </>}
  </section>
}
