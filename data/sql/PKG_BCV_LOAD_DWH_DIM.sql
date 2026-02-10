--------------------------------------------------------
--  DDL for Package PKG_BCV_LOAD_DWH_DIM
--------------------------------------------------------

  CREATE OR REPLACE EDITIONABLE PACKAGE "MZB_BCV_LOAD"."PKG_BCV_LOAD_DWH_DIM" AS 

   /******************************************************************************
      NAME:       PKG_BCV_LOAD_INDIVIDUAL_DIM
      PURPOSE:

      REVISIONS:
      Ver        Date         Author           Description
      ---------  ----------   ---------------  ------------------------------------
      1.0        30-JAN-2018  GANGAN           Package to load individual dim tables in the mart
   ******************************************************************************/
   --GLOBAL VARIABLES
   gv_batchexecid   NUMBER := 50001;
   gv_checkpoint    VARCHAR2 (100) := 'Load_Individual_Dim';
   gv_object_name   VARCHAR2 (100) := 'PKG_BCV_LOAD_DWH_DIM';
   v_startdt        DATE;
   v_startdt_char   VARCHAR2(10)   := TO_CHAR(sysdate,'DD/MM/YYYY');
   LVTOTCNT         NUMBER := 0;

    PROCEDURE MAIN (p_execid NUMBER);

    PROCEDURE prc_load_individual_dim(p_execid NUMBER);

    PROCEDURE prc_load_indiv_address_dim(p_execid NUMBER);

    PROCEDURE prc_load_indiv_email_dim(p_execid NUMBER);

    PROCEDURE prc_load_household_dim(p_execid NUMBER);

    PROCEDURE prc_load_prp_account_dim(p_execid NUMBER);

     PROCEDURE prc_collect_dwh_count (p_execid NUMBER, p_status OUT NUMBER);

END PKG_BCV_LOAD_DWH_DIM;

/
