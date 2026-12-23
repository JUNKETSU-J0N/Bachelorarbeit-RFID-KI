package de.bachelor.lager.rfid.model;

public record ScanRequest(String measurementSession, Long expectedRevision, String requestId) {}
