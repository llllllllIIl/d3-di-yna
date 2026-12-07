import { Neato } from "../types";

const GEN3_CLEANING_MODE = 'vacuula.gen3.cleaningMode'

export function getGen3CleaningMode(): Neato.Gen3.CleaningMode {
    return Number(localStorage.getItem(GEN3_CLEANING_MODE)) === Neato.Gen3.CleaningMode.NORMAL
        ? Neato.Gen3.CleaningMode.NORMAL : Neato.Gen3.CleaningMode.ECO
}

export function setGen3CleaningMode(mode: Neato.Gen3.CleaningMode) {
    localStorage.setItem(GEN3_CLEANING_MODE, String(mode))
}
export function getGen3NavigationMode(): Neato.Gen3.CleaningNavigationMode {
    return Number(localStorage.getItem('vacuula.gen3.navigationMode')) || Neato.Gen3.CleaningNavigationMode.NORMAL
}

export function getGen4CleaningMode(): Neato.Gen4.CleaningMode {
    return localStorage.getItem('vacuula.gen4.cleaningMode') as (Neato.Gen4.CleaningMode | null) || Neato.Gen4.CleaningMode.ECO
}
export function getGen4NavigationMode(): Neato.Gen4.CleaningNavigationMode {
    return localStorage.getItem('vacuula.gen4.navigationMode') as (Neato.Gen4.CleaningNavigationMode | null) || Neato.Gen4.CleaningNavigationMode.NORMAL
}

