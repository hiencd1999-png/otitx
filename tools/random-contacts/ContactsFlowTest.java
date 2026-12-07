package com.example.fxproject.ext;

import com.android.ddmlib.*;
import java.lang.reflect.*;
import java.nio.charset.StandardCharsets;
import java.util.*;

public final class ContactsFlowTest {
    static void check(boolean value,String why) {if(!value)throw new AssertionError(why);}
    public static void main(String[] args)throws Exception {
        final int[] calls={0,0};final boolean[] fail={false};final List<String> tokens=new ArrayList<>();
        IDevice device=(IDevice)Proxy.newProxyInstance(ContactsFlowTest.class.getClassLoader(),new Class<?>[]{IDevice.class},(proxy,method,values)->{
            if(method.getName().equals("isOnline"))return true;
            if(method.getName().equals("installPackage")){calls[0]++;return null;}
            if(method.getName().equals("executeShellCommand")){
                calls[1]++;String command=(String)values[0];String token=command.substring(command.lastIndexOf(' ')+1);tokens.add(token);
                String output=fail[0]?"OTISTX_CONTACTS_ERROR provider unavailable":"Broadcast completed: result=-1, data=\"OTISTX_CONTACTS_OK token="+token+" count=40 preserved=7\"";
                byte[] data=output.getBytes(StandardCharsets.UTF_8);((IShellOutputReceiver)values[1]).addOutput(data,0,data.length);return null;
            }
            if(method.getName().equals("toString"))return "FakeContactsDevice";
            throw new AssertionError("Unexpected device operation: "+method.getName());
        });
        SyntheticContacts.end();SyntheticContacts.ready(device);check(calls[1]==0,"No Change commit must mean no contacts writes");
        SyntheticContacts.committed();
        Thread other=new Thread(()->SyntheticContacts.ready(device));other.start();other.join();check(calls[1]==0,"Do not reuse another device worker's state");
        SyntheticContacts.ready(device);SyntheticContacts.ready(device);check(calls[0]==1&&calls[1]==1,"One batch per successful Change");
        SyntheticContacts.end();SyntheticContacts.ready(device);check(calls[1]==1,"Cleanup removes the previous Change context");
        SyntheticContacts.committed();fail[0]=true;
        try {SyntheticContacts.ready(device);throw new AssertionError("Failure must be visible");}catch(IllegalStateException expected){check(expected.getMessage().contains("Change đã áp dụng"),"Do not imply rollback after a committed Change");}
        fail[0]=false;SyntheticContacts.ready(device);check(tokens.get(1).equals(tokens.get(2)),"Retry must use the same batch token");
        check(!tokens.get(0).equals(tokens.get(1)),"Each Change gets a new token");
        SyntheticContacts.end();
        Class.forName("com.example.fxproject.ext.RecoveryTransaction").getDeclaredMethods();
        Class.forName("com.example.fxproject.ext.AutoChange").getDeclaredMethods();
        System.out.println("PASS commit gating, one batch, retry token, thread/device isolation, failure reporting, patched JVM verification");
    }
}
