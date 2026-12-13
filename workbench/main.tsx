import {createRoot} from 'react-dom/client'
import {App} from './App'
createRoot(document.getElementById('root')!).render(
  <App expanded={!matchMedia('(max-width:1100px)').matches}/>
)
