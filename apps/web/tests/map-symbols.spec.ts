import {test,expect} from '@playwright/test'
import {targetSymbol} from '../src/mapSymbols'
import type {Target} from '../src/orbit'

test('launch pads and satellite catalogues have distinct map symbols',()=>{
  const marker=(id:string,layer:Target['layer'],extra:Partial<Target>={})=>
    targetSymbol({id,layer,name:'',point:[0,0],...extra})
  expect(marker('pad-123','city')).toBe('rocket')
  expect(marker('city-123','city')).toBe('city')
  expect(marker('s25544','space',{identity:{NORAD:'25544'}})).toBe('iss')
  expect(marker('s48274','space',{identity:{NORAD:'48274'}})).toBe('tiangong')
  expect(marker('g123','geo')).toBe('geo')
  expect(marker('g32299','geo',{search:'Astra'})).toBe('broadcast')
  expect(['l','b','w','r','n','e','s'].map(prefix=>marker(prefix+'123','space')))
    .toEqual(['starlink','dawn','weatherSat','observation','science','navigation','satellite'])
})
