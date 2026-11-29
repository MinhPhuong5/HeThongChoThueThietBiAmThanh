import type {Reporter} from '@playwright/test/reporter';
import {readdirSync,unlinkSync,existsSync} from 'node:fs';
import {resolve,join} from 'node:path';
// Keep screenshots on failure; the user requested terminal results without Markdown reports.
export default class TerminalArtifacts implements Reporter{
 onEnd(){const root=resolve(import.meta.dirname,'../../.test-artifacts/browser');if(!existsSync(root))return;
  const clean=(folder:string)=>{for(const entry of readdirSync(folder,{withFileTypes:true})){const path=join(folder,entry.name);if(entry.isDirectory())clean(path);else if(entry.name==='error-context.md'&&(resolve(path).startsWith(root+'/')||resolve(path).startsWith(root+'\\')))unlinkSync(path);}};clean(root);
 }
}
