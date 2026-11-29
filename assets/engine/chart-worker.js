importScripts('pyodide.js');

self.onmessage = async ({data}) => {
  try {
    const py = await loadPyodide({indexURL: new URL('.', self.location.href).href});
    await py.loadPackage('tzdata');
    const response = await fetch('sources.json');
    if (!response.ok) throw new Error('Could not load the chart engine.');
    py.FS.mkdirTree('/home/pyodide/caelum_engine');
    for (const [file, source] of Object.entries(await response.json())) {
      py.FS.writeFile('/home/pyodide/caelum_engine/' + file, source);
    }
    py.globals.set('request_json', JSON.stringify(data));
    const result = py.runPython(`
import json
from caelum_engine.chart import BirthInput, ChartOptions, western_chart, vedic_chart
request = json.loads(request_json)
birth = BirthInput(**request["birth"])
calculate = western_chart if request["tradition"] == "western" else vedic_chart
json.dumps(calculate(birth, ChartOptions(house_system=request["houseSystem"])))
`);
    self.postMessage({chart: JSON.parse(result)});
  } catch (error) {
    self.postMessage({error: error.message});
  }
};
