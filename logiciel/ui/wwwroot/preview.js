// Le worker appartient à la vue. Il n'envoie aucune commande au scanner.
export function previewController(host, changeShape) {
    const checkbox=host.querySelector('.preview-toggle');
    const label=host.querySelector('.mesh-label');
    const status=host.querySelector('.mesh-status');
    let scan, worker, result, failed=false;
    try {checkbox.checked=localStorage.getItem('scanpi.preview')==='on';} catch {}

    function message(text,problem=false) {
        if(status.textContent!==text)status.textContent=text;
        status.classList.toggle('problem',problem);
    }
    function stopWorker() {
        worker?.terminate();
        worker=null;
    }
    function display(mesh) {
        const mode=mesh ? (scan.simulation?'simulation':'real') : 'cylinder';
        if(host.dataset.mesh===mode)return;
        changeShape(mesh?.positions);
        host.dataset.mesh=mode;
        label.textContent=mesh ? (scan.simulation?'Maillage simulé':'Maillage estimé') : 'Cylindre';
    }
    function fail(text) {
        stopWorker();
        failed=true;
        message(text || 'Aperçu impossible. Décoche puis recoche Preview pour réessayer.',true);
    }
    function build() {
        const {id,simulation,views,first}=scan;
        if(!/^scan-[0-9]+$/.test(id))return fail('Identifiant de scan invalide.');
        const urls=simulation?[]:Array.from({length:views},(_,n)=>
            new URL('api/scans/'+id+'/image_'+String(n+1).padStart(4,'0')+'.jpg',document.baseURI).href);
        message('Calcul du premier maillage…');
        try {
            const job=worker=new Worker(new URL('./preview-worker.js',import.meta.url));
            job.onmessage=({data})=>{
                if(worker!==job || data.id!==scan.id)return;
                if(data.type==='error')return fail(data.message);
                if(data.type==='progress')return message('Analyse des silhouettes · '+data.done+' / '+data.total);
                if(data.type==='mesh') {
                    stopWorker();
                    result=data;
                    refresh();
                }
            };
            job.onerror=()=>{if(worker===job) fail();};
            job.postMessage({id,urls,views,simulation,elevation:first});
        } catch {fail();}
    }
    function refresh() {
        if(!checkbox.checked) {
            stopWorker();
            display(null);
            message('Maillage après le premier tour');
            return;
        }
        if(!scan?.id)return message('Activé · après le premier tour');
        if(failed || worker)return;
        if(result) {
            display(result);
            const mode=scan.simulation?'Démo':'Enveloppe approximative';
            message(mode+' · '+result.used+' vues · '+(result.positions.length/9).toLocaleString('fr-FR')+' triangles');
            return;
        }
        // La dernière photo est prise avant le déplacement qui ramène le plateau à 0°.
        if(scan.taken>=scan.views && (scan.ring>=2 || scan.state==='completed')) return build();
        if(['error','cancelled'].includes(scan.state))return message('Premier tour incomplet');
        if(scan.views===scan.taken)return message('Retour du plateau à 0°…');
        message('Premier tour · '+scan.taken+' / '+scan.views+' vues');
    }
    function toggle() {
        try {localStorage.setItem('scanpi.preview',checkbox.checked?'on':'off');} catch {}
        failed=false;
        refresh();
    }
    checkbox.addEventListener('change',toggle);
    return {
        update(next) {
            if(next.id!==scan?.id || next.simulation!==scan?.simulation) {
                stopWorker();
                result=null;
                failed=false;
                display(null);
            }
            scan=next;
            refresh();
        },
        dispose(){stopWorker();checkbox.removeEventListener('change',toggle);}
    };
}
