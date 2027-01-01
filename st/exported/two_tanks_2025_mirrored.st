PROGRAM two_tanks_2025_mirrored
VAR
    Polowa1 AT %I1.0 : BOOL; (* half mark of tank 1 *)
    Pelny1 AT %I1.1 : BOOL; (* full mark of tank 1 *)
    Polowa2 AT %I1.2 : BOOL; (* half mark of tank 2 *)
    Pelny2 AT %I1.3 : BOOL; (* full mark of tank 2 *)
    Zbiornik1 AT %Q0.0 : BOOL; (* pump of tank 1 *)
    Zbiornik2 AT %Q0.1 : BOOL; (* pump of tank 2 *)
END_VAR

(* Network 1: assumed *)
Zbiornik1 := (Polowa1 AND Polowa2 AND NOT Pelny2)
    OR (NOT Polowa1 AND Polowa2 AND NOT Pelny1)
    OR (NOT Polowa2 AND Polowa1 AND NOT Pelny2)
    OR (NOT Polowa2 AND NOT Polowa1);

(* Network 2: from the report *)
Zbiornik2 := (Polowa2 AND Polowa1 AND NOT Pelny1)
    OR (NOT Polowa2 AND Polowa1 AND NOT Pelny2)
    OR (NOT Polowa1 AND Polowa2 AND NOT Pelny1)
    OR (NOT Polowa1 AND NOT Polowa2);

END_PROGRAM
