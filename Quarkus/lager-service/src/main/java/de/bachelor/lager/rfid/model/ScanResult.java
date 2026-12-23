package de.bachelor.lager.rfid.model;

import de.bachelor.lager.shelf.model.ShelfState;

public record ScanResult(ShelfState state, String action, int slot, String tagCode, Integer colourId) {}
