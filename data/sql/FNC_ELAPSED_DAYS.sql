--------------------------------------------------------
--  DDL for Function FNC_ELAPSED_DAYS
--------------------------------------------------------

  CREATE OR REPLACE EDITIONABLE FUNCTION "MZB_BCV_STG"."FNC_ELAPSED_DAYS" ( l_date in DATE)
return number DETERMINISTIC
IS
BEGIN
  return trunc( (sysdate - l_date) );
END fnc_elapsed_time_in_secs;

/
